from datetime import timedelta

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.security import OAuth2PasswordRequestForm
from pydantic import ValidationError
from sqlalchemy import case, func, or_, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from . import schemas
from .ai_service import ai_service, is_likely_duplicate
from .db import get_db
from .models import AiPrediction, Device, MessageHop, Resource, SosMessage, SyncLog, User, utcnow
from .security import (create_token, get_current_user, hash_password, require_admin,
                       require_device_key, verify_password)

router = APIRouter(prefix="/api")

URGENCY_RANK = case({"Critical": 0, "High": 1, "Medium": 2, "Low": 3}, value=SosMessage.urgency, else_=4)


def iso(dt):
    return dt.isoformat() + "Z" if dt else None


def msg_to_dict(m: SosMessage, hops: list[MessageHop] | None = None) -> dict:
    d = {
        "message_id": m.message_id,
        "sender_id": m.sender_id,
        "uploaded_by": m.uploaded_by,
        "text": m.text,
        "latitude": m.latitude,
        "longitude": m.longitude,
        "created_at": iso(m.created_at),
        "received_at": iso(m.received_at),
        "hop_count": m.hop_count,
        "ttl": m.ttl,
        "status": m.status,
        "user_category": m.user_category,
        "ai_category": m.ai_category,
        "ai_urgency": m.ai_urgency,
        "category": m.category,
        "urgency": m.urgency,
        "people_count": m.people_count,
        "needs": [n for n in m.needs.split(",") if n],
        "duplicate_of": m.duplicate_of,
        "assigned_team": m.assigned_team,
        "corrected": m.corrected,
        "corrected_by": m.corrected_by,
    }
    if hops is not None:
        d["path"] = [h.device_id for h in sorted(hops, key=lambda h: h.hop_index)]
    return d


# ------------------------------------------------------------------ health
@router.get("/health")
def health():
    return {"status": "ok", "model_version": ai_service.version, "using_trained_models": ai_service.using_models}


# ------------------------------------------------------------------ auth
@router.post("/auth/login")
def login(form: OAuth2PasswordRequestForm = Depends(), db: Session = Depends(get_db)):
    user = db.scalar(select(User).where(User.username == form.username))
    if user is None or not verify_password(form.password, user.password_hash):
        raise HTTPException(401, "Wrong username or password")
    return {"access_token": create_token(user.username, user.role), "token_type": "bearer",
            "username": user.username, "role": user.role}


@router.get("/auth/me")
def me(user: User = Depends(get_current_user)):
    return {"username": user.username, "role": user.role}


@router.post("/users", status_code=201)
def create_user(body: schemas.UserCreate, _: User = Depends(require_admin), db: Session = Depends(get_db)):
    if db.scalar(select(User).where(User.username == body.username)):
        raise HTTPException(409, "Username already exists")
    db.add(User(username=body.username, password_hash=hash_password(body.password), role=body.role))
    db.commit()
    return {"username": body.username, "role": body.role}


# ------------------------------------------------------------------ phone -> server sync
@router.post("/sync", response_model=schemas.SyncOut, dependencies=[Depends(require_device_key)])
def sync(body: schemas.SyncIn, db: Session = Depends(get_db)):
    accepted: list[str] = []
    duplicates: list[str] = []
    rejected: list[str] = []

    device = db.scalar(select(Device).where(Device.device_id == body.device_id))
    if device is None:
        device = Device(device_id=body.device_id, sync_count=0)
        db.add(device)
    device.last_seen = utcnow()
    device.sync_count += 1
    db.commit()

    for raw in body.messages:
        try:
            m = schemas.SosIn(**raw)
        except (ValidationError, TypeError):
            rejected.append(str(raw.get("message_id", "?")) if isinstance(raw, dict) else "?")
            continue

        if db.scalar(select(SosMessage.id).where(SosMessage.message_id == m.message_id)) is not None:
            duplicates.append(m.message_id)
            continue

        pred = ai_service.predict(m.text)
        dup_of = find_duplicate(db, m)
        user_cat = m.valid_user_category()
        row = SosMessage(
            message_id=m.message_id, sender_id=m.sender_id, uploaded_by=body.device_id, text=m.text,
            latitude=m.latitude, longitude=m.longitude, created_at=m.created_at,
            hop_count=m.hop_count, ttl=m.ttl, status="SYNCED",
            user_category=user_cat, ai_category=pred["category"], ai_urgency=pred["urgency"],
            category=user_cat or pred["category"], urgency=pred["urgency"],
            people_count=pred["people_count"], needs=",".join(pred["needs"]), duplicate_of=dup_of,
        )
        db.add(row)
        try:
            db.flush()
        except IntegrityError:  # same message arrived from two phones at the same moment
            db.rollback()
            duplicates.append(m.message_id)
            continue

        path = list(m.path) or [m.sender_id]
        if path[-1] != body.device_id:
            path.append(body.device_id)
        for i, dev in enumerate(path):
            db.add(MessageHop(message_id=m.message_id, hop_index=i, device_id=dev[:64]))
        db.add(AiPrediction(
            message_id=m.message_id, model_version=pred["model_version"], category=pred["category"],
            urgency=pred["urgency"], category_confidence=pred["category_confidence"],
            urgency_confidence=pred["urgency_confidence"], people_count=pred["people_count"],
            needs=",".join(pred["needs"]), duplicate_of=dup_of))
        db.commit()
        accepted.append(m.message_id)

    db.add(SyncLog(device_id=body.device_id, received_count=len(body.messages), new_count=len(accepted),
                   duplicate_count=len(duplicates), rejected_count=len(rejected)))
    db.commit()
    return schemas.SyncOut(accepted=accepted, duplicates=duplicates, rejected=rejected)


def find_duplicate(db: Session, m: schemas.SosIn) -> str | None:
    """Flag (never delete) a likely repeat of a recent nearby request."""
    window = timedelta(hours=3)
    recent = db.scalars(
        select(SosMessage)
        .where(SosMessage.created_at >= m.created_at - window, SosMessage.created_at <= m.created_at + window)
        .order_by(SosMessage.created_at.asc()).limit(300)
    ).all()
    for old in recent:
        if is_likely_duplicate(m.text, m.latitude, m.longitude, old.text, old.latitude, old.longitude):
            return old.duplicate_of or old.message_id
    return None


# ------------------------------------------------------------------ dashboard
@router.get("/requests")
def list_requests(
    category: str | None = None, urgency: str | None = None, status: str | None = None,
    q: str | None = Query(default=None, max_length=100),
    limit: int = Query(default=200, ge=1, le=1000), offset: int = Query(default=0, ge=0),
    _: User = Depends(get_current_user), db: Session = Depends(get_db),
):
    stmt = select(SosMessage)
    if category:
        stmt = stmt.where(SosMessage.category == category)
    if urgency:
        stmt = stmt.where(SosMessage.urgency == urgency)
    if status:
        stmt = stmt.where(SosMessage.status == status)
    if q:
        like = f"%{q}%"
        stmt = stmt.where(or_(SosMessage.text.ilike(like), SosMessage.message_id.ilike(like)))
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(stmt.order_by(URGENCY_RANK, SosMessage.created_at.desc()).limit(limit).offset(offset)).all()
    return {"total": total, "items": [msg_to_dict(r) for r in rows]}


def _get_or_404(db: Session, message_id: str) -> SosMessage:
    row = db.scalar(select(SosMessage).where(SosMessage.message_id == message_id))
    if row is None:
        raise HTTPException(404, "Request not found")
    return row


@router.get("/requests/{message_id}")
def get_request(message_id: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    row = _get_or_404(db, message_id)
    hops = db.scalars(select(MessageHop).where(MessageHop.message_id == message_id)).all()
    return msg_to_dict(row, hops)


@router.patch("/requests/{message_id}")
def patch_request(message_id: str, body: schemas.RequestPatch, user: User = Depends(get_current_user),
                  db: Session = Depends(get_db)):
    row = _get_or_404(db, message_id)
    if body.category is not None and body.category != row.category:
        row.category = body.category
    if body.urgency is not None and body.urgency != row.urgency:
        row.urgency = body.urgency
    if body.status is not None:
        row.status = body.status
    if body.assigned_team is not None:
        row.assigned_team = body.assigned_team.strip() or None
        if row.assigned_team and row.status in ("PENDING", "SYNCED") and body.status is None:
            row.status = "ASSIGNED"
    # Original AI values stay in ai_category / ai_urgency; the final values are in category / urgency (AI-06).
    row.corrected = (row.category != row.ai_category) or (row.urgency != row.ai_urgency)
    if row.corrected:
        row.corrected_by = user.username
    row.updated_at = utcnow()
    db.commit()
    hops = db.scalars(select(MessageHop).where(MessageHop.message_id == message_id)).all()
    return msg_to_dict(row, hops)


@router.get("/stats")
def stats(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    def grouped(col):
        return {k or "UNKNOWN": v for k, v in db.execute(select(col, func.count()).group_by(col)).all()}

    return {
        "total": db.scalar(select(func.count()).select_from(SosMessage)) or 0,
        "by_status": grouped(SosMessage.status),
        "by_category": grouped(SosMessage.category),
        "by_urgency": grouped(SosMessage.urgency),
        "devices": db.scalar(select(func.count()).select_from(Device)) or 0,
        "model_version": ai_service.version,
    }


@router.get("/predictions/{message_id}")
def predictions(message_id: str, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    rows = db.scalars(select(AiPrediction).where(AiPrediction.message_id == message_id)
                      .order_by(AiPrediction.id.desc())).all()
    return [{"model_version": r.model_version, "category": r.category, "urgency": r.urgency,
             "category_confidence": r.category_confidence, "urgency_confidence": r.urgency_confidence,
             "created_at": iso(r.created_at)} for r in rows]


# ------------------------------------------------------------------ resources (basic records)
def res_to_dict(r: Resource) -> dict:
    return {"id": r.id, "name": r.name, "kind": r.kind, "quantity": r.quantity,
            "location_text": r.location_text, "notes": r.notes, "created_at": iso(r.created_at)}


@router.get("/resources")
def list_resources(_: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return [res_to_dict(r) for r in db.scalars(select(Resource).order_by(Resource.id.desc())).all()]


@router.post("/resources", status_code=201)
def add_resource(body: schemas.ResourceIn, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = Resource(**body.model_dump())
    db.add(r)
    db.commit()
    return res_to_dict(r)


@router.delete("/resources/{rid}", status_code=204)
def delete_resource(rid: int, _: User = Depends(get_current_user), db: Session = Depends(get_db)):
    r = db.get(Resource, rid)
    if r is None:
        raise HTTPException(404, "Resource not found")
    db.delete(r)
    db.commit()
