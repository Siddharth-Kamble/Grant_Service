import uuid
from datetime import datetime
from typing import Optional
from pydantic import BaseModel, field_validator, model_validator
from app.models.grant import PermissionLevel
from datetime import timezone, timedelta


class GrantCreate(BaseModel):
    grantor_id: uuid.UUID
    grantee_id: uuid.UUID
    document_id: uuid.UUID
    permission: PermissionLevel
    expires_at: datetime

    @field_validator("expires_at")
    @classmethod
    def expiry_must_be_future(cls, v: datetime) -> datetime:
        # Ensure timezone-aware
        if v.tzinfo is None:
            raise ValueError("expires_at must be timezone-aware")
        now = datetime.now(timezone.utc)
        if v <= now + timedelta(minutes=1):
            raise ValueError("expires_at must be at least 1 minute in the future")
        return v

    @model_validator(mode="after")
    def grantor_not_grantee(self) -> "GrantCreate":
        if self.grantor_id == self.grantee_id:
            raise ValueError("grantor and grantee cannot be the same user")
        return self


class GrantResponse(BaseModel):
    id: uuid.UUID
    grantor_id: uuid.UUID
    grantee_id: uuid.UUID
    document_id: uuid.UUID
    permission: PermissionLevel
    expires_at: datetime
    revoked_at: Optional[datetime]
    created_at: datetime
    is_active: bool

    model_config = {"from_attributes": True}


class GrantStatusResponse(BaseModel):
    grant_id: uuid.UUID
    is_active: bool
    is_revoked: bool
    is_expired: bool
    permission: Optional[PermissionLevel]
    expires_at: Optional[datetime]


class GrantSummary(BaseModel):
    document_id: uuid.UUID
    total_grants: int
    active_grants: int
    revoked_grants: int
    expired_grants: int
    permissions: dict[str, int]
