import uuid
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import get_db
from app.schemas.grant import GrantCreate, GrantResponse, GrantStatusResponse, GrantSummary
from app.services import grant_service
from app.services.grant_service import (
    NotFoundError,
    DuplicateActiveGrantError,
    ForbiddenError,
    InvalidStateError,
)

router = APIRouter(prefix="/grants", tags=["grants"])


def _to_response(grant) -> GrantResponse:
    return GrantResponse(
        id=grant.id,
        grantor_id=grant.grantor_id,
        grantee_id=grant.grantee_id,
        document_id=grant.document_id,
        permission=grant.permission,
        expires_at=grant.expires_at,
        revoked_at=grant.revoked_at,
        created_at=grant.created_at,
        is_active=grant.is_active,
    )


@router.post("", response_model=GrantResponse, status_code=status.HTTP_201_CREATED)
async def create_grant(
    payload: GrantCreate,
    db: AsyncSession = Depends(get_db),
):
    try:
        grant = await grant_service.create_grant(db, payload)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except DuplicateActiveGrantError as e:
        raise HTTPException(status_code=409, detail=str(e))
    except ValueError as e:
        raise HTTPException(status_code=422, detail=str(e))
    return _to_response(grant)


@router.get("", response_model=list[GrantResponse])
async def list_grants(
    grantor_id: Optional[uuid.UUID] = Query(None),
    grantee_id: Optional[uuid.UUID] = Query(None),
    document_id: Optional[uuid.UUID] = Query(None),
    active_only: bool = Query(False),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
):
    grants = await grant_service.list_grants(
        db,
        grantor_id=grantor_id,
        grantee_id=grantee_id,
        document_id=document_id,
        active_only=active_only,
        skip=skip,
        limit=limit,
    )
    return [_to_response(g) for g in grants]


@router.get("/{grant_id}", response_model=GrantResponse)
async def get_grant(grant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    try:
        grant = await grant_service.get_grant(db, grant_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return _to_response(grant)


@router.delete("/{grant_id}", response_model=GrantResponse)
async def revoke_grant(
    grant_id: uuid.UUID,
    requestor_id: uuid.UUID = Query(..., description="ID of the user revoking the grant"),
    db: AsyncSession = Depends(get_db),
):
    try:
        grant = await grant_service.revoke_grant(db, grant_id, requestor_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    except ForbiddenError as e:
        raise HTTPException(status_code=403, detail=str(e))
    except InvalidStateError as e:
        raise HTTPException(status_code=409, detail=str(e))
    return _to_response(grant)


@router.get("/{grant_id}/check", response_model=GrantStatusResponse)
async def check_grant_status(grant_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    try:
        grant = await grant_service.check_grant_status(db, grant_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
    return GrantStatusResponse(
        grant_id=grant.id,
        is_active=grant.is_active,
        is_revoked=grant.is_revoked,
        is_expired=grant.is_expired,
        permission=grant.permission,
        expires_at=grant.expires_at,
    )


@router.get("/summary/{document_id}", response_model=GrantSummary, tags=["bonus"])
async def get_grant_summary(document_id: uuid.UUID, db: AsyncSession = Depends(get_db)):
    try:
        return await grant_service.get_grant_summary(db, document_id)
    except NotFoundError as e:
        raise HTTPException(status_code=404, detail=str(e))
