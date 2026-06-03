"""seed data

Revision ID: 002
Revises: 001
Create Date: 2024-01-01 00:01:00.000000

"""
from typing import Sequence, Union
from alembic import op
from datetime import datetime, timezone

revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "grants_svc"

# Deterministic UUIDs
ALICE_ID = "a0000000-0000-0000-0000-000000000001"
BOB_ID   = "b0000000-0000-0000-0000-000000000002"
CAROL_ID = "c0000000-0000-0000-0000-000000000003"

Q1_REPORT_ID      = "d0000000-0000-0000-0000-000000000001"
PRODUCT_ROADMAP_ID = "d0000000-0000-0000-0000-000000000002"
BUDGET_2026_ID    = "d0000000-0000-0000-0000-000000000003"

NOW = "2024-01-01 00:00:00+00"


def upgrade() -> None:
    op.execute(
        f"""
        INSERT INTO {SCHEMA}.users (id, name, email, created_at) VALUES
        ('{ALICE_ID}', 'Alice', 'alice@example.com', '{NOW}'),
        ('{BOB_ID}',   'Bob',   'bob@example.com',   '{NOW}'),
        ('{CAROL_ID}', 'Carol', 'carol@example.com', '{NOW}')
        ON CONFLICT DO NOTHING
        """
    )
    op.execute(
        f"""
        INSERT INTO {SCHEMA}.documents (id, title, created_at) VALUES
        ('{Q1_REPORT_ID}',       'Q1 Report',       '{NOW}'),
        ('{PRODUCT_ROADMAP_ID}', 'Product Roadmap', '{NOW}'),
        ('{BUDGET_2026_ID}',     'Budget 2026',     '{NOW}')
        ON CONFLICT DO NOTHING
        """
    )


def downgrade() -> None:
    op.execute(
        f"""
        DELETE FROM {SCHEMA}.documents
        WHERE id IN ('{Q1_REPORT_ID}', '{PRODUCT_ROADMAP_ID}', '{BUDGET_2026_ID}')
        """
    )
    op.execute(
        f"""
        DELETE FROM {SCHEMA}.users
        WHERE id IN ('{ALICE_ID}', '{BOB_ID}', '{CAROL_ID}')
        """
    )
