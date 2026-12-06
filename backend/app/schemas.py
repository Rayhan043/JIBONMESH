from datetime import datetime, timezone
from typing import Literal

from pydantic import BaseModel, Field, field_validator

from .ai_service import CATEGORIES, URGENCIES

Status = Literal["PENDING", "SYNCED", "ASSIGNED", "IN_PROGRESS", "RESOLVED"]
CategoryT = Literal["Medical", "Rescue", "Food", "Water", "Shelter", "Other"]
UrgencyT = Literal["Critical", "High", "Medium", "Low"]


class SosIn(BaseModel):
    """One SOS message as sent by a phone."""

    message_id: str = Field(min_length=8, max_length=64)
    sender_id: str = Field(min_length=1, max_length=64)
    text: str = Field(min_length=1, max_length=2000)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    created_at: datetime
    hop_count: int = Field(default=0, ge=0, le=100)
    ttl: int = Field(default=10, ge=0, le=100)
    path: list[str] = Field(default_factory=list, max_length=100)
    category: str | None = None  # optional quick option picked by the user; "UNKNOWN" otherwise
    urgency: str | None = None

    @field_validator("created_at")
    @classmethod
    def to_naive_utc(cls, v: datetime) -> datetime:
        if v.tzinfo is not None:
            v = v.astimezone(timezone.utc).replace(tzinfo=None)
        return v

    def valid_user_category(self) -> str | None:
        return self.category if self.category in CATEGORIES else None


class SyncIn(BaseModel):
    device_id: str = Field(min_length=1, max_length=64)
    messages: list[dict] = Field(max_length=500)


class SyncOut(BaseModel):
    accepted: list[str]
    duplicates: list[str]
    rejected: list[str]


class RequestPatch(BaseModel):
    category: CategoryT | None = None
    urgency: UrgencyT | None = None
    status: Status | None = None
    assigned_team: str | None = Field(default=None, max_length=80)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    password: str = Field(min_length=6, max_length=128)
    role: Literal["admin", "operator"] = "operator"


class ResourceIn(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    kind: str = Field(min_length=1, max_length=40)
    quantity: int = Field(default=1, ge=0, le=1_000_000)
    location_text: str = Field(default="", max_length=160)
    notes: str = Field(default="", max_length=2000)


__all__ = ["SosIn", "SyncIn", "SyncOut", "RequestPatch", "UserCreate", "ResourceIn", "URGENCIES"]
