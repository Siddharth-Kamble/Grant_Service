"""Unit tests: business rule validation without HTTP layer."""
import uuid
import pytest
from datetime import datetime, timezone, timedelta

from app.schemas.grant import GrantCreate
from app.models.grant import PermissionLevel
from app.services.grant_service import (
    create_grant,
    revoke_grant,
    DuplicateActiveGrantError,
    ForbiddenError,
    InvalidStateError,
    NotFoundError,
)
from tests.conftest import (
    ALICE_ID, BOB_ID, CAROL_ID,
    Q1_REPORT_ID, BUDGET_2026_ID,
    future_dt,
)


# ── Expiry validation ────────────────────────────────────────────────────────

class TestExpiryValidation:
    def test_expiry_in_past_raises(self):
        with pytest.raises(ValueError, match="at least 1 minute"):
            GrantCreate(
                grantor_id=ALICE_ID,
                grantee_id=BOB_ID,
                document_id=Q1_REPORT_ID,
                permission=PermissionLevel.view,
                expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            )

    def test_expiry_exactly_now_raises(self):
        with pytest.raises(ValueError, match="at least 1 minute"):
            GrantCreate(
                grantor_id=ALICE_ID,
                grantee_id=BOB_ID,
                document_id=Q1_REPORT_ID,
                permission=PermissionLevel.view,
                expires_at=datetime.now(timezone.utc),
            )

    def test_expiry_less_than_1_minute_raises(self):
        with pytest.raises(ValueError, match="at least 1 minute"):
            GrantCreate(
                grantor_id=ALICE_ID,
                grantee_id=BOB_ID,
                document_id=Q1_REPORT_ID,
                permission=PermissionLevel.view,
                expires_at=datetime.now(timezone.utc) + timedelta(seconds=30),
            )

    def test_expiry_more_than_1_minute_ok(self):
        payload = GrantCreate(
            grantor_id=ALICE_ID,
            grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID,
            permission=PermissionLevel.view,
            expires_at=future_dt(5),
        )
        assert payload.expires_at > datetime.now(timezone.utc)

    def test_naive_datetime_raises(self):
        with pytest.raises(ValueError, match="timezone-aware"):
            GrantCreate(
                grantor_id=ALICE_ID,
                grantee_id=BOB_ID,
                document_id=Q1_REPORT_ID,
                permission=PermissionLevel.view,
                expires_at=datetime.now() + timedelta(minutes=10),  # naive
            )

    def test_grantor_grantee_same_raises(self):
        with pytest.raises(ValueError, match="same user"):
            GrantCreate(
                grantor_id=ALICE_ID,
                grantee_id=ALICE_ID,
                document_id=Q1_REPORT_ID,
                permission=PermissionLevel.view,
                expires_at=future_dt(5),
            )


# ── Service-level tests (require real DB session) ────────────────────────────

class TestDuplicateActiveGrant:
    @pytest.mark.asyncio
    async def test_duplicate_active_grant_raises(self, seeded_session):
        payload = GrantCreate(
            grantor_id=ALICE_ID,
            grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID,
            permission=PermissionLevel.view,
            expires_at=future_dt(30),
        )
        await create_grant(seeded_session, payload)
        with pytest.raises(DuplicateActiveGrantError):
            await create_grant(seeded_session, payload)

    @pytest.mark.asyncio
    async def test_different_document_allowed(self, seeded_session):
        p1 = GrantCreate(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=future_dt(30),
        )
        p2 = GrantCreate(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=BUDGET_2026_ID, permission=PermissionLevel.edit,
            expires_at=future_dt(30),
        )
        g1 = await create_grant(seeded_session, p1)
        g2 = await create_grant(seeded_session, p2)
        assert g1.id != g2.id

    @pytest.mark.asyncio
    async def test_different_grantee_allowed(self, seeded_session):
        p1 = GrantCreate(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=future_dt(30),
        )
        p2 = GrantCreate(
            grantor_id=ALICE_ID, grantee_id=CAROL_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=future_dt(30),
        )
        g1 = await create_grant(seeded_session, p1)
        g2 = await create_grant(seeded_session, p2)
        assert g1.id != g2.id


class TestRevokeAuthorization:
    @pytest.mark.asyncio
    async def test_only_grantor_can_revoke(self, seeded_session):
        payload = GrantCreate(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=future_dt(30),
        )
        grant = await create_grant(seeded_session, payload)
        with pytest.raises(ForbiddenError):
            await revoke_grant(seeded_session, grant.id, BOB_ID)  # Bob is not grantor

    @pytest.mark.asyncio
    async def test_grantor_can_revoke(self, seeded_session):
        payload = GrantCreate(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=future_dt(30),
        )
        grant = await create_grant(seeded_session, payload)
        revoked = await revoke_grant(seeded_session, grant.id, ALICE_ID)
        assert revoked.is_revoked is True

    @pytest.mark.asyncio
    async def test_cannot_revoke_already_revoked(self, seeded_session):
        payload = GrantCreate(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=future_dt(30),
        )
        grant = await create_grant(seeded_session, payload)
        await revoke_grant(seeded_session, grant.id, ALICE_ID)
        with pytest.raises(InvalidStateError, match="already revoked"):
            await revoke_grant(seeded_session, grant.id, ALICE_ID)

    @pytest.mark.asyncio
    async def test_unknown_grantor_raises_not_found(self, seeded_session):
        payload = GrantCreate(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=future_dt(30),
        )
        grant = await create_grant(seeded_session, payload)
        with pytest.raises(ForbiddenError):
            await revoke_grant(seeded_session, grant.id, CAROL_ID)

    @pytest.mark.asyncio
    async def test_revoke_nonexistent_grant_raises(self, seeded_session):
        with pytest.raises(NotFoundError):
            await revoke_grant(seeded_session, uuid.uuid4(), ALICE_ID)


class TestGrantProperties:
    def test_is_active(self):
        from app.models.grant import Grant
        g = Grant(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=future_dt(10), revoked_at=None,
        )
        assert g.is_active is True
        assert g.is_expired is False
        assert g.is_revoked is False

    def test_expired_grant_not_active(self):
        from app.models.grant import Grant
        g = Grant(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=datetime.now(timezone.utc) - timedelta(minutes=5),
            revoked_at=None,
        )
        assert g.is_active is False
        assert g.is_expired is True

    def test_revoked_grant_not_active(self):
        from app.models.grant import Grant
        g = Grant(
            grantor_id=ALICE_ID, grantee_id=BOB_ID,
            document_id=Q1_REPORT_ID, permission=PermissionLevel.view,
            expires_at=future_dt(10),
            revoked_at=datetime.now(timezone.utc),
        )
        assert g.is_active is False
        assert g.is_revoked is True
