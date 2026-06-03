import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime, ForeignKey, Enum as SAEnum, UniqueConstraint, Index
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
import enum
from app.db.base import Base


class PermissionLevel(str, enum.Enum):
    view = "view"
    edit = "edit"
    admin = "admin"


class Grant(Base):
    __tablename__ = "grants"
    __table_args__ = (
        # Only one *active* (non-revoked, non-expired) grant per grantee/document pair
        # enforced at app level; unique index on active grants only handled via partial index
        UniqueConstraint("grantee_id", "document_id", name="uq_active_grant"),
        Index("ix_grants_grantee_document", "grantee_id", "document_id"),
        {"schema": "grants_svc"},
    )

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    grantor_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("grants_svc.users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    grantee_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("grants_svc.users.id", ondelete="RESTRICT"),
        nullable=False,
    )
    document_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True),
        ForeignKey("grants_svc.documents.id", ondelete="RESTRICT"),
        nullable=False,
    )
    permission: Mapped[PermissionLevel] = mapped_column(
        SAEnum(PermissionLevel, schema="grants_svc"), nullable=False
    )
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    grantor: Mapped["User"] = relationship(  # noqa: F821
        "User", foreign_keys=[grantor_id], back_populates="grants_given"
    )
    grantee: Mapped["User"] = relationship(  # noqa: F821
        "User", foreign_keys=[grantee_id], back_populates="grants_received"
    )
    document: Mapped["Document"] = relationship(  # noqa: F821
        "Document", back_populates="grants"
    )

    @property
    def is_revoked(self) -> bool:
        return self.revoked_at is not None

    @property
    def is_expired(self) -> bool:
        expires = self.expires_at
        # SQLite returns naive datetimes; treat them as UTC
        if expires.tzinfo is None:
            expires = expires.replace(tzinfo=timezone.utc)
        return datetime.now(timezone.utc) >= expires

    @property
    def is_active(self) -> bool:
        return not self.is_revoked and not self.is_expired
