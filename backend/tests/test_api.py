import os
import secrets
import tempfile
import uuid

_tmp = tempfile.mkdtemp()
TEST_SYNC_API_KEY = secrets.token_urlsafe(32)
TEST_ADMIN_USERNAME = f"test-{uuid.uuid4().hex}"
TEST_ADMIN_PASSWORD = secrets.token_urlsafe(32)
os.environ["DATABASE_URL"] = f"sqlite:///{_tmp}/test.db"
os.environ["MODEL_DIR"] = f"{_tmp}/no-models"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(32)
os.environ["SYNC_API_KEY"] = TEST_SYNC_API_KEY
os.environ["ADMIN_USERNAME"] = TEST_ADMIN_USERNAME
os.environ["ADMIN_PASSWORD"] = TEST_ADMIN_PASSWORD

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.ai_service import extract_people, rule_category, rule_urgency  # noqa: E402
from app.main import app  # noqa: E402

KEY = {"X-API-Key": TEST_SYNC_API_KEY}


def sos(text="আমার মা অসুস্থ, ওষুধ দরকার, আমরা ৩ জন, এখনই আসুন", lat=23.8, lon=90.4, **kw):
    d = {"message_id": str(uuid.uuid4()), "sender_id": "jm-aaaa1111", "text": text,
         "latitude": lat, "longitude": lon, "created_at": "2026-12-04T10:00:00.123456Z",
         "hop_count": 1, "ttl": 10, "path": ["jm-aaaa1111", "jm-bbbb2222"], "category": "UNKNOWN"}
    d.update(kw)
    return d


@pytest.fixture(scope="module")
def client():
    with TestClient(app) as c:
        yield c


@pytest.fixture(scope="module")
def auth(client):
    r = client.post("/api/auth/login", data={"username": TEST_ADMIN_USERNAME, "password": TEST_ADMIN_PASSWORD})
    assert r.status_code == 200
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_health(client):
    assert client.get("/api/health").json()["status"] == "ok"


def test_sync_requires_key(client):
    r = client.post("/api/sync", json={"device_id": "d1", "messages": []})
    assert r.status_code == 401


def test_requests_require_login(client):
    assert client.get("/api/requests").status_code == 401


def test_sync_saves_once_and_dedups(client, auth):
    m = sos()
    body = {"device_id": "jm-bbbb2222", "messages": [m]}
    r1 = client.post("/api/sync", json=body, headers=KEY).json()
    assert r1["accepted"] == [m["message_id"]]
    r2 = client.post("/api/sync", json={"device_id": "jm-cccc3333", "messages": [m]}, headers=KEY).json()
    assert r2["duplicates"] == [m["message_id"]] and r2["accepted"] == []
    items = client.get("/api/requests", headers=auth).json()["items"]
    assert len([i for i in items if i["message_id"] == m["message_id"]]) == 1
    row = [i for i in items if i["message_id"] == m["message_id"]][0]
    assert row["category"] == "Medical" and row["urgency"] == "Critical" and row["people_count"] == 3
    detail = client.get(f"/api/requests/{m['message_id']}", headers=auth).json()
    assert detail["path"] == ["jm-aaaa1111", "jm-bbbb2222"]


def test_invalid_message_is_rejected_not_fatal(client):
    bad = {"message_id": "short", "text": ""}
    good = sos(text="we need drinking water, tubewell is submerged", lat=24.5, lon=91.0)
    r = client.post("/api/sync", json={"device_id": "d9", "messages": [bad, good]}, headers=KEY).json()
    assert r["accepted"] == [good["message_id"]] and len(r["rejected"]) == 1


def test_operator_correction_keeps_original(client, auth):
    m = sos(text="need food, we are hungry", lat=22.0, lon=89.0)
    client.post("/api/sync", json={"device_id": "d2", "messages": [m]}, headers=KEY)
    r = client.patch(f"/api/requests/{m['message_id']}", json={"category": "Shelter", "status": "ASSIGNED",
                                                              "assigned_team": "Team A"}, headers=auth).json()
    assert r["category"] == "Shelter" and r["ai_category"] == "Food"
    assert r["corrected"] is True and r["status"] == "ASSIGNED" and r["assigned_team"] == "Team A"


def test_duplicate_flagged_not_deleted(client, auth):
    a = sos(text="Help! trapped on roof, 4 people, please send boat", lat=23.1, lon=90.1)
    b = sos(text="Help! trapped on roof, 4 people, please send a boat", lat=23.1001, lon=90.1001)
    client.post("/api/sync", json={"device_id": "d3", "messages": [a]}, headers=KEY)
    client.post("/api/sync", json={"device_id": "d3", "messages": [b]}, headers=KEY)
    items = {i["message_id"]: i for i in client.get("/api/requests", headers=auth).json()["items"]}
    assert items[b["message_id"]]["duplicate_of"] == a["message_id"]
    assert a["message_id"] in items and b["message_id"] in items


def test_filters_and_stats(client, auth):
    r = client.get("/api/requests?category=Water", headers=auth).json()
    assert r["total"] >= 1 and all(i["category"] == "Water" for i in r["items"])
    assert client.get("/api/stats", headers=auth).json()["total"] >= 4


def test_resources(client, auth):
    r = client.post("/api/resources", json={"name": "Boat 1", "kind": "boat", "quantity": 2}, headers=auth)
    assert r.status_code == 201
    assert any(x["name"] == "Boat 1" for x in client.get("/api/resources", headers=auth).json())


def test_rules():
    assert rule_category("খাবার পানি নেই") == "Water"
    assert rule_category("we are trapped by the flood water") == "Rescue"
    assert rule_category("hello") == "Other"
    assert rule_urgency("not urgent, whenever you can") == "Low"
    assert extract_people("আমরা ৫ জন আছি") == 5
