import uuid
import pytest
import pytest_asyncio
from datetime import datetime, timezone, timedelta
from typing import AsyncGenerator
from httpx import AsyncClient, ASGITransport
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.user import User
from app.models.document import Document
from app.models.grant import Grant, PermissionLevel

# Use SQLite for unit/integration tests (no Postgres needed for CI)
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"

# Deterministic seed UUIDs (mirrors seed migration)
ALICE_ID = uuid.UUID("a0000000-0000-0000-0000-000000000001")
BOB_ID   = uuid.UUID("b0000000-0000-0000-0000-000000000002")
CAROL_ID = uuid.UUID("c0000000-0000-0000-0000-000000000003")

Q1_REPORT_ID       = uuid.UUID("d0000000-0000-0000-0000-000000000001")
PRODUCT_ROADMAP_ID = uuid.UUID("d0000000-0000-0000-0000-000000000002")
BUDGET_2026_ID     = uuid.UUID("d0000000-0000-0000-0000-000000000003")


@pytest_asyncio.fixture(scope="function")
async def db_engine():
    engine = create_async_engine(TEST_DATABASE_URL, echo=False)
    # SQLite doesn't support schemas — patch table args
    for table in Base.metadata.tables.values():
        table.schema = None
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    yield engine
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
    await engine.dispose()


@pytest_asyncio.fixture(scope="function")
async def db_session(db_engine) -> AsyncGenerator[AsyncSession, None]:
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)
    async with session_factory() as session:
        yield session


@pytest_asyncio.fixture(scope="function")
async def seeded_session(db_session: AsyncSession) -> AsyncSession:
    now = datetime.now(timezone.utc)
    db_session.add_all([
        User(id=ALICE_ID, name="Alice", email="alice@example.com", created_at=now),
        User(id=BOB_ID,   name="Bob",   email="bob@example.com",   created_at=now),
        User(id=CAROL_ID, name="Carol", email="carol@example.com", created_at=now),
        Document(id=Q1_REPORT_ID,       title="Q1 Report",       created_at=now),
        Document(id=PRODUCT_ROADMAP_ID, title="Product Roadmap", created_at=now),
        Document(id=BUDGET_2026_ID,     title="Budget 2026",     created_at=now),
    ])
    await db_session.commit()
    return db_session


@pytest_asyncio.fixture(scope="function")
async def client(db_engine) -> AsyncGenerator[AsyncClient, None]:
    session_factory = async_sessionmaker(db_engine, expire_on_commit=False)

    async def override_get_db():
        async with session_factory() as session:
            # Seed data
            existing = await session.get(User, ALICE_ID)
            if existing is None:
                now = datetime.now(timezone.utc)
                session.add_all([
                    User(id=ALICE_ID, name="Alice", email="alice@example.com", created_at=now),
                    User(id=BOB_ID,   name="Bob",   email="bob@example.com",   created_at=now),
                    User(id=CAROL_ID, name="Carol", email="carol@example.com", created_at=now),
                    Document(id=Q1_REPORT_ID,       title="Q1 Report",       created_at=now),
                    Document(id=PRODUCT_ROADMAP_ID, title="Product Roadmap", created_at=now),
                    Document(id=BUDGET_2026_ID,     title="Budget 2026",     created_at=now),
                ])
                await session.commit()
            yield session

    app.dependency_overrides[get_db] = override_get_db
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as ac:
        yield ac
    app.dependency_overrides.clear()


def future_dt(minutes: int = 10) -> datetime:
    return datetime.now(timezone.utc) + timedelta(minutes=minutes)
