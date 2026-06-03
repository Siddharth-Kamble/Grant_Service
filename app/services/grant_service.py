import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.exc import IntegrityError

import structlog

from app.models.grant import Grant, PermissionLevel
from app.models.user import User
from app.models.document import Document
from app.schemas.grant import GrantCreate, GrantSummary

logger = structlog.get_logger(__name__)


class GrantServiceError(Exception):
    pass


class NotFoundError(GrantServiceError):
    pass


class DuplicateActiveGrantError(GrantServiceError):
    pass


class ForbiddenError(GrantServiceError):
    pass


class InvalidStateError(GrantServiceError):
    pass


async def _get_or_404(session: AsyncSession, model, id_: uuid.UUID, label: str):
    obj = await session.get(model, id_)
    if obj is None:
        raise NotFoundError(f"{label} {id_} not found")
    return obj


async def create_grant(session: AsyncSession, payload: GrantCreate) -> Grant:
    # Validate referenced entities exist
    await _get_or_404(session, User, payload.grantor_id, "User (grantor)")
    await _get_or_404(session, User, payload.grantee_id, "User (grantee)")
    await _get_or_404(session, Document, payload.document_id, "Document")

    # Check for existing active grant for this grantee/document pair
    now = datetime.now(timezone.utc)
    existing_stmt = select(Grant).where(
        and_(
            Grant.grantee_id == payload.grantee_id,
            Grant.document_id == payload.document_id,
            Grant.revoked_at.is_(None),
            Grant.expires_at > now,
        )
    )
    result = await session.execute(existing_stmt)
    existing = result.scalar_one_or_none()
    if existing:
        raise DuplicateActiveGrantError(
            f"An active grant already exists for grantee {payload.grantee_id} "
            f"on document {payload.document_id}"
        )

    grant = Grant(
        grantor_id=payload.grantor_id,
        grantee_id=payload.grantee_id,
        document_id=payload.document_id,
        permission=payload.permission,
        expires_at=payload.expires_at,
    )
    session.add(grant)
    try:
        await session.commit()
        await session.refresh(grant)
    except IntegrityError as exc:
        await session.rollback()
        logger.warning("integrity_error_on_grant_create", error=str(exc))
        raise DuplicateActiveGrantError("Concurrent duplicate grant detected") from exc

    logger.info(
        "grant_created",
        grant_id=str(grant.id),
        grantor_id=str(grant.grantor_id),
        grantee_id=str(grant.grantee_id),
        document_id=str(grant.document_id),
        permission=grant.permission,
    )
    return grant


async def list_grants(
    session: AsyncSession,
    grantor_id: Optional[uuid.UUID] = None,
    grantee_id: Optional[uuid.UUID] = None,
    document_id: Optional[uuid.UUID] = None,
    active_only: bool = False,
    skip: int = 0,
    limit: int = 50,
) -> list[Grant]:
    stmt = select(Grant)
    filters = []
    if grantor_id:
        filters.append(Grant.grantor_id == grantor_id)
    if grantee_id:
        filters.append(Grant.grantee_id == grantee_id)
    if document_id:
        filters.append(Grant.document_id == document_id)
    if active_only:
        now = datetime.now(timezone.utc)
        filters.append(Grant.revoked_at.is_(None))
        filters.append(Grant.expires_at > now)
    if filters:
        stmt = stmt.where(and_(*filters))
    stmt = stmt.offset(skip).limit(limit).order_by(Grant.created_at.desc())
    result = await session.execute(stmt)
    return list(result.scalars().all())


async def get_grant(session: AsyncSession, grant_id: uuid.UUID) -> Grant:
    grant = await session.get(Grant, grant_id)
    if grant is None:
        raise NotFoundError(f"Grant {grant_id} not found")
    return grant


async def revoke_grant(
    session: AsyncSession, grant_id: uuid.UUID, requestor_id: uuid.UUID
) -> Grant:
    grant = await get_grant(session, grant_id)

    if grant.grantor_id != requestor_id:
        raise ForbiddenError("Only the creator of a grant can revoke it")

    if grant.is_revoked:
        raise InvalidStateError("Grant is already revoked")

    if grant.is_expired:
        raise InvalidStateError("Cannot revoke an expired grant")

    grant.revoked_at = datetime.now(timezone.utc)
    await session.commit()
    await session.refresh(grant)

    logger.info(
        "grant_revoked",
        grant_id=str(grant.id),
        requestor_id=str(requestor_id),
    )
    return grant


async def check_grant_status(session: AsyncSession, grant_id: uuid.UUID) -> Grant:
    return await get_grant(session, grant_id)


async def get_grant_summary(
    session: AsyncSession, document_id: uuid.UUID
) -> GrantSummary:
    await _get_or_404(session, Document, document_id, "Document")

    now = datetime.now(timezone.utc)
    result = await session.execute(
        select(Grant).where(Grant.document_id == document_id)
    )
    grants = result.scalars().all()

    active, revoked, expired = 0, 0, 0
    permissions: dict[str, int] = {}
    for g in grants:
        if g.is_revoked:
            revoked += 1
        elif g.is_expired:
            expired += 1
        else:
            active += 1
        perm = g.permission.value
        permissions[perm] = permissions.get(perm, 0) + 1

    return GrantSummary(
        document_id=document_id,
        total_grants=len(grants),
        active_grants=active,
        revoked_grants=revoked,
        expired_grants=expired,
        permissions=permissions,
    )
