"""initial schema

Revision ID: 001
Revises:
Create Date: 2024-01-01 00:00:00.000000

"""
from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql

revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None

SCHEMA = "grants_svc"


def upgrade() -> None:
    op.execute(f"CREATE SCHEMA IF NOT EXISTS {SCHEMA}")

    # Create enum type
    op.execute(
        f"CREATE TYPE {SCHEMA}.permissionlevel AS ENUM ('view', 'edit', 'admin')"
    )

    op.create_table(
        "users",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("email"),
        schema=SCHEMA,
    )

    op.create_table(
        "documents",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("title", sa.String(500), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("id"),
        schema=SCHEMA,
    )

    op.create_table(
        "grants",
        sa.Column("id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("grantor_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("grantee_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("document_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column(
            "permission",
            postgresql.ENUM(
                "view", "edit", "admin",
                name="permissionlevel",
                schema=SCHEMA,
                create_type=False,
            ),
            nullable=False,
        ),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.ForeignKeyConstraint(
            ["grantor_id"], [f"{SCHEMA}.users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["grantee_id"], [f"{SCHEMA}.users.id"], ondelete="RESTRICT"
        ),
        sa.ForeignKeyConstraint(
            ["document_id"], [f"{SCHEMA}.documents.id"], ondelete="RESTRICT"
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("grantee_id", "document_id", name="uq_active_grant"),
        schema=SCHEMA,
    )

    op.create_index(
        "ix_grants_grantee_document",
        "grants",
        ["grantee_id", "document_id"],
        schema=SCHEMA,
    )

    # Partial index: only one active (non-revoked, non-expired) grant per grantee/doc
    op.execute(
        f"""
        CREATE UNIQUE INDEX uq_active_grant_partial
        ON {SCHEMA}.grants (grantee_id, document_id)
        WHERE revoked_at IS NULL
        """
    )


def downgrade() -> None:
    op.execute(f"DROP INDEX IF EXISTS {SCHEMA}.uq_active_grant_partial")
    op.drop_index("ix_grants_grantee_document", table_name="grants", schema=SCHEMA)
    op.drop_table("grants", schema=SCHEMA)
    op.drop_table("documents", schema=SCHEMA)
    op.drop_table("users", schema=SCHEMA)
    op.execute(f"DROP TYPE IF EXISTS {SCHEMA}.permissionlevel")
    op.execute(f"DROP SCHEMA IF EXISTS {SCHEMA} CASCADE")
