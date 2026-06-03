# Document Access Grant Service

A REST API that manages document access grants — create, list, retrieve, revoke, and check grants with permissions (`view`, `edit`, `admin`) and expiration times.

---

## Database Configuration

| Setting | Value |
|---|---|
| Host | localhost |
| Port | 5432 |
| Username | postgres |
| Password | 1535 |
| Database | grant_service |
| Schema | grants_svc |

Connection string:
```
postgresql+asyncpg://postgres:1535@localhost:5432/grant_service
```

---

## Tech Stack

| Layer | Library |
|---|---|
| Framework | FastAPI |
| ORM | SQLAlchemy 2.0 (async) |
| DB Driver | asyncpg |
| Database | PostgreSQL 16 |
| Migrations | Alembic |
| Validation | Pydantic v2 |
| Logging | structlog |
| Testing | pytest + pytest-asyncio |

---

## Quick Start (Docker)

```bash
# 1. Clone / unzip the project
cd grants-service

# 2. Start Postgres + API (uses your credentials automatically)
docker compose up --build

# 3. API is live at http://localhost:8000
# 4. Swagger docs: http://localhost:8000/docs
```

---

## Local Development

### Prerequisites
- Python 3.11+
- PostgreSQL running locally with user `postgres` / password `1535`

### Setup

```bash
# Create virtual environment
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate

# Install dependencies
pip install fastapi uvicorn sqlalchemy asyncpg alembic pydantic pydantic-settings structlog python-dotenv pytest pytest-asyncio httpx aiosqlite greenlet

# Create the database in PostgreSQL first
psql -U postgres -c "CREATE DATABASE grant_service;"

# Run migrations (creates schema + tables + seed data)
alembic upgrade head

# Start the server
uvicorn app.main:app --reload --port 8000
```

---

## Running Tests

Tests use SQLite in-memory — no PostgreSQL needed.

```bash
pytest                          # all tests
pytest tests/unit/              # unit tests only
pytest tests/integration/       # integration tests only
pytest -v                       # verbose output
pytest --cov=app                # with coverage
```

---

## API Endpoints

| Method | Path | Description |
|---|---|---|
| `POST` | `/grants` | Create a grant |
| `GET` | `/grants` | List grants (filterable) |
| `GET` | `/grants/{id}` | Get a single grant |
| `DELETE` | `/grants/{id}?requestor_id=` | Revoke a grant |
| `GET` | `/grants/{id}/check` | Check if grant is active |
| `GET` | `/grants/summary/{doc_id}` | Grant summary for a document |
| `GET` | `/health` | Health check |

---

## Seed Data

The migration `002_seed_data` inserts deterministic UUIDs:

**Users**

| Name | ID |
|---|---|
| Alice | `a0000000-0000-0000-0000-000000000001` |
| Bob | `b0000000-0000-0000-0000-000000000002` |
| Carol | `c0000000-0000-0000-0000-000000000003` |

**Documents**

| Title | ID |
|---|---|
| Q1 Report | `d0000000-0000-0000-0000-000000000001` |
| Product Roadmap | `d0000000-0000-0000-0000-000000000002` |
| Budget 2026 | `d0000000-0000-0000-0000-000000000003` |

---

## Example Requests

```bash
# Create a grant (Alice shares Q1 Report with Bob)
curl -X POST http://localhost:8000/grants \
  -H "Content-Type: application/json" \
  -d '{
    "grantor_id": "a0000000-0000-0000-0000-000000000001",
    "grantee_id": "b0000000-0000-0000-0000-000000000002",
    "document_id": "d0000000-0000-0000-0000-000000000001",
    "permission": "view",
    "expires_at": "2027-01-01T00:00:00+00:00"
  }'

# List all grants
curl http://localhost:8000/grants

# Check grant status
curl http://localhost:8000/grants/<grant-id>/check

# Revoke a grant
curl -X DELETE "http://localhost:8000/grants/<grant-id>?requestor_id=a0000000-0000-0000-0000-000000000001"

# Get document summary
curl http://localhost:8000/grants/summary/d0000000-0000-0000-0000-000000000001
```

---

## IntelliJ Database Connection

Open the Database panel (View → Tool Windows → Database) and add a PostgreSQL data source:

| Field | Value |
|---|---|
| Host | localhost |
| Port | 5432 |
| User | postgres |
| Password | 1535 |
| Database | grant_service |

---

## Project Structure

```
grants-service/
├── alembic/
│   ├── versions/
│   │   ├── 001_initial_schema.py
│   │   └── 002_seed_data.py
│   ├── env.py
│   └── script.py.mako
├── app/
│   ├── api/grants.py
│   ├── core/config.py
│   ├── core/logging.py
│   ├── db/base.py
│   ├── db/session.py
│   ├── models/
│   ├── schemas/grant.py
│   ├── services/grant_service.py
│   └── main.py
├── tests/
│   ├── unit/test_grant_rules.py
│   ├── integration/test_grants_api.py
│   └── conftest.py
├── alembic.ini
├── docker-compose.yml
├── Dockerfile
├── pyproject.toml
├── .env
├── .env.example
└── README.md
```
