import uuid
from datetime import datetime, timezone
from sqlalchemy import String, DateTime
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column, relationship
from app.db.base import Base


class User(Base):
    __tablename__ = "users"
    __table_args__ = {"schema": "grants_svc"}

    id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), primary_key=True, default=uuid.uuid4
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=lambda: datetime.now(timezone.utc)
    )

    grants_given: Mapped[list["Grant"]] = relationship(  # noqa: F821
        "Grant", foreign_keys="Grant.grantor_id", back_populates="grantor"
    )
    grants_received: Mapped[list["Grant"]] = relationship(  # noqa: F821
        "Grant", foreign_keys="Grant.grantee_id", back_populates="grantee"
    )
