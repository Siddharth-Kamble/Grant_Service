"""Integration tests: all endpoints against real in-memory DB via ASGI client."""
import uuid
import pytest
from datetime import datetime, timezone, timedelta
from httpx import AsyncClient

from tests.conftest import (
    ALICE_ID, BOB_ID, CAROL_ID,
    Q1_REPORT_ID, PRODUCT_ROADMAP_ID, BUDGET_2026_ID,
    future_dt,
)


def grant_payload(**overrides) -> dict:
    base = {
        "grantor_id": str(ALICE_ID),
        "grantee_id": str(BOB_ID),
        "document_id": str(Q1_REPORT_ID),
        "permission": "view",
        "expires_at": future_dt(30).isoformat(),
    }
    base.update(overrides)
    return base


# ── POST /grants ─────────────────────────────────────────────────────────────

class TestCreateGrant:
    async def test_create_returns_201(self, client: AsyncClient):
        r = await client.post("/grants", json=grant_payload())
        assert r.status_code == 201
        data = r.json()
        assert data["grantor_id"] == str(ALICE_ID)
        assert data["grantee_id"] == str(BOB_ID)
        assert data["permission"] == "view"
        assert data["is_active"] is True
        assert data["revoked_at"] is None

    async def test_create_all_permissions(self, client: AsyncClient):
        for i, perm in enumerate(["view", "edit", "admin"]):
            # use a different grantee per permission to avoid duplicate
            grantee = [BOB_ID, CAROL_ID, ALICE_ID][i]  # Alice grants to herself won't work
            if grantee == ALICE_ID:
                continue
            r = await client.post("/grants", json=grant_payload(
                grantee_id=str(grantee),
                document_id=str([Q1_REPORT_ID, PRODUCT_ROADMAP_ID, BUDGET_2026_ID][i]),
                permission=perm,
            ))
            assert r.status_code == 201, r.text

    async def test_create_unknown_grantor_returns_404(self, client: AsyncClient):
        r = await client.post("/grants", json=grant_payload(grantor_id=str(uuid.uuid4())))
        assert r.status_code == 404

    async def test_create_unknown_grantee_returns_404(self, client: AsyncClient):
        r = await client.post("/grants", json=grant_payload(grantee_id=str(uuid.uuid4())))
        assert r.status_code == 404

    async def test_create_unknown_document_returns_404(self, client: AsyncClient):
        r = await client.post("/grants", json=grant_payload(document_id=str(uuid.uuid4())))
        assert r.status_code == 404

    async def test_duplicate_active_grant_returns_409(self, client: AsyncClient):
        await client.post("/grants", json=grant_payload())
        r = await client.post("/grants", json=grant_payload())
        assert r.status_code == 409

    async def test_expiry_in_past_returns_422(self, client: AsyncClient):
        past = (datetime.now(timezone.utc) - timedelta(hours=1)).isoformat()
        r = await client.post("/grants", json=grant_payload(expires_at=past))
        assert r.status_code == 422

    async def test_expiry_less_than_1_minute_returns_422(self, client: AsyncClient):
        soon = (datetime.now(timezone.utc) + timedelta(seconds=10)).isoformat()
        r = await client.post("/grants", json=grant_payload(expires_at=soon))
        assert r.status_code == 422

    async def test_missing_fields_returns_422(self, client: AsyncClient):
        r = await client.post("/grants", json={"grantor_id": str(ALICE_ID)})
        assert r.status_code == 422


# ── GET /grants ───────────────────────────────────────────────────────────────

class TestListGrants:
    async def test_list_empty(self, client: AsyncClient):
        r = await client.get("/grants")
        assert r.status_code == 200
        assert r.json() == []

    async def test_list_returns_created_grant(self, client: AsyncClient):
        await client.post("/grants", json=grant_payload())
        r = await client.get("/grants")
        assert r.status_code == 200
        assert len(r.json()) == 1

    async def test_filter_by_grantee(self, client: AsyncClient):
        await client.post("/grants", json=grant_payload())
        await client.post("/grants", json=grant_payload(
            grantee_id=str(CAROL_ID),
            document_id=str(PRODUCT_ROADMAP_ID),
        ))
        r = await client.get(f"/grants?grantee_id={BOB_ID}")
        assert r.status_code == 200
        data = r.json()
        assert len(data) == 1
        assert data[0]["grantee_id"] == str(BOB_ID)

    async def test_filter_by_document(self, client: AsyncClient):
        await client.post("/grants", json=grant_payload())
        await client.post("/grants", json=grant_payload(
            grantee_id=str(CAROL_ID),
            document_id=str(BUDGET_2026_ID),
        ))
        r = await client.get(f"/grants?document_id={Q1_REPORT_ID}")
        data = r.json()
        assert all(d["document_id"] == str(Q1_REPORT_ID) for d in data)

    async def test_active_only_filter(self, client: AsyncClient):
        create_r = await client.post("/grants", json=grant_payload())
        grant_id = create_r.json()["id"]
        # Revoke it
        await client.delete(f"/grants/{grant_id}?requestor_id={ALICE_ID}")
        r = await client.get("/grants?active_only=true")
        assert r.status_code == 200
        assert r.json() == []

    async def test_pagination(self, client: AsyncClient):
        # Create two grants for different grantees
        await client.post("/grants", json=grant_payload())
        await client.post("/grants", json=grant_payload(
            grantee_id=str(CAROL_ID), document_id=str(PRODUCT_ROADMAP_ID)
        ))
        r = await client.get("/grants?limit=1&skip=0")
        assert len(r.json()) == 1

    async def test_invalid_limit_returns_422(self, client: AsyncClient):
        r = await client.get("/grants?limit=0")
        assert r.status_code == 422


# ── GET /grants/{id} ──────────────────────────────────────────────────────────

class TestGetGrant:
    async def test_get_existing_grant(self, client: AsyncClient):
        create_r = await client.post("/grants", json=grant_payload())
        grant_id = create_r.json()["id"]
        r = await client.get(f"/grants/{grant_id}")
        assert r.status_code == 200
        assert r.json()["id"] == grant_id

    async def test_get_nonexistent_returns_404(self, client: AsyncClient):
        r = await client.get(f"/grants/{uuid.uuid4()}")
        assert r.status_code == 404

    async def test_get_invalid_uuid_returns_422(self, client: AsyncClient):
        r = await client.get("/grants/not-a-uuid")
        assert r.status_code == 422


# ── DELETE /grants/{id} ───────────────────────────────────────────────────────

class TestRevokeGrant:
    async def test_revoke_by_grantor_returns_200(self, client: AsyncClient):
        create_r = await client.post("/grants", json=grant_payload())
        grant_id = create_r.json()["id"]
        r = await client.delete(f"/grants/{grant_id}?requestor_id={ALICE_ID}")
        assert r.status_code == 200
        data = r.json()
        assert data["revoked_at"] is not None
        assert data["is_active"] is False

    async def test_revoke_by_non_grantor_returns_403(self, client: AsyncClient):
        create_r = await client.post("/grants", json=grant_payload())
        grant_id = create_r.json()["id"]
        r = await client.delete(f"/grants/{grant_id}?requestor_id={BOB_ID}")
        assert r.status_code == 403

    async def test_revoke_already_revoked_returns_409(self, client: AsyncClient):
        create_r = await client.post("/grants", json=grant_payload())
        grant_id = create_r.json()["id"]
        await client.delete(f"/grants/{grant_id}?requestor_id={ALICE_ID}")
        r = await client.delete(f"/grants/{grant_id}?requestor_id={ALICE_ID}")
        assert r.status_code == 409

    async def test_revoke_nonexistent_returns_404(self, client: AsyncClient):
        r = await client.delete(f"/grants/{uuid.uuid4()}?requestor_id={ALICE_ID}")
        assert r.status_code == 404

    async def test_revoke_missing_requestor_returns_422(self, client: AsyncClient):
        create_r = await client.post("/grants", json=grant_payload())
        grant_id = create_r.json()["id"]
        r = await client.delete(f"/grants/{grant_id}")  # missing requestor_id
        assert r.status_code == 422


# ── GET /grants/{id}/check ────────────────────────────────────────────────────

class TestCheckGrantStatus:
    async def test_active_grant_check(self, client: AsyncClient):
        create_r = await client.post("/grants", json=grant_payload())
        grant_id = create_r.json()["id"]
        r = await client.get(f"/grants/{grant_id}/check")
        assert r.status_code == 200
        data = r.json()
        assert data["is_active"] is True
        assert data["is_revoked"] is False
        assert data["is_expired"] is False
        assert data["permission"] == "view"

    async def test_revoked_grant_check(self, client: AsyncClient):
        create_r = await client.post("/grants", json=grant_payload())
        grant_id = create_r.json()["id"]
        await client.delete(f"/grants/{grant_id}?requestor_id={ALICE_ID}")
        r = await client.get(f"/grants/{grant_id}/check")
        assert r.status_code == 200
        data = r.json()
        assert data["is_active"] is False
        assert data["is_revoked"] is True

    async def test_check_nonexistent_returns_404(self, client: AsyncClient):
        r = await client.get(f"/grants/{uuid.uuid4()}/check")
        assert r.status_code == 404


# ── GET /grants/summary/{document_id} ─────────────────────────────────────────

class TestGrantSummary:
    async def test_summary_empty_document(self, client: AsyncClient):
        r = await client.get(f"/grants/summary/{Q1_REPORT_ID}")
        assert r.status_code == 200
        data = r.json()
        assert data["total_grants"] == 0
        assert data["active_grants"] == 0

    async def test_summary_with_grants(self, client: AsyncClient):
        await client.post("/grants", json=grant_payload())
        await client.post("/grants", json=grant_payload(
            grantee_id=str(CAROL_ID), permission="edit"
        ))
        r = await client.get(f"/grants/summary/{Q1_REPORT_ID}")
        assert r.status_code == 200
        data = r.json()
        assert data["total_grants"] == 2
        assert data["active_grants"] == 2

    async def test_summary_after_revoke(self, client: AsyncClient):
        create_r = await client.post("/grants", json=grant_payload())
        grant_id = create_r.json()["id"]
        await client.delete(f"/grants/{grant_id}?requestor_id={ALICE_ID}")
        r = await client.get(f"/grants/summary/{Q1_REPORT_ID}")
        data = r.json()
        assert data["revoked_grants"] == 1
        assert data["active_grants"] == 0

    async def test_summary_unknown_document_returns_404(self, client: AsyncClient):
        r = await client.get(f"/grants/summary/{uuid.uuid4()}")
        assert r.status_code == 404


# ── Health check ──────────────────────────────────────────────────────────────

class TestHealth:
    async def test_health(self, client: AsyncClient):
        r = await client.get("/health")
        assert r.status_code == 200
        assert r.json()["status"] == "ok"
