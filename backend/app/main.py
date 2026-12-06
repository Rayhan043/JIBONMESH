from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import select, text

from . import models  # noqa: F401  (registers tables)
from .ai_service import ai_service
from .api import router
from .config import settings
from .db import Base, SessionLocal, engine
from .models import User
from .security import hash_password


@asynccontextmanager
async def lifespan(_: FastAPI):
    if engine.dialect.name == "postgresql":
        try:  # PostGIS is available in the docker-compose database image
            with engine.begin() as conn:
                conn.execute(text("CREATE EXTENSION IF NOT EXISTS postgis"))
        except Exception as exc:
            print(f"[db] PostGIS extension not enabled ({exc}); continuing with plain lat/lon columns")
    Base.metadata.create_all(engine)
    with SessionLocal() as db:
        if db.scalar(select(User).where(User.username == settings.admin_username)) is None:
            db.add(User(username=settings.admin_username, password_hash=hash_password(settings.admin_password), role="admin"))
            db.commit()
    ai_service.load(settings.model_dir)
    print(f"[ai] model version: {ai_service.version}")
    yield


app = FastAPI(title="JIBONMESH API", version="1.0.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=[o.strip() for o in settings.cors_origins.split(",") if o.strip()],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.include_router(router)
