# Arogyaone Backend (Phase 2 — Database & Migrations)

Modular FastAPI backend for **Arogyaone**, a transparent healthcare discovery and reference cost-optimization platform focused initially on Madhya Pradesh (including Bhopal), backed by **Supabase PostgreSQL**.

## Requirements

- **Python:** `3.13.15` (pinned in [`.python-version`](.python-version))
- **Database:** Supabase PostgreSQL (Session Pooler, SSL required)
- **Package Manager:** `uv` (or `pip` inside the virtual environment)

## Local Setup

1. Navigate to the backend directory:
   ```powershell
   cd backend
   ```

2. Create an isolated virtual environment using Python 3.13.15:
   ```powershell
   uv venv .venv --python 3.13.15
   ```

3. Activate the virtual environment:
   ```powershell
   .\.venv\Scripts\Activate.ps1
   ```

4. Install dependencies:
   ```powershell
   uv pip install -r requirements.txt
   ```

5. Configure environment variables:
   ```powershell
   Copy-Item .env.example .env
   ```
   Set `DATABASE_URL` in `.env` using your Supabase PostgreSQL Session Pooler URI with `sslmode=require`. Never commit `.env` or share credentials.

## Database Migrations (Alembic)

All schema changes are managed with Alembic using `DATABASE_URL` from `.env`:

```powershell
# Inspect current applied revision
alembic current

# Generate offline SQL preview
alembic upgrade head --sql

# Apply migrations to Supabase PostgreSQL
alembic upgrade head
```

## Dataset Ingestion

Import the validated archive (`Dataset/Arogyaone_Final_Dataset.zip`) from `backend/`:

```powershell
# Validate archive and preview counts without modifying the database
python -m scripts.import_dataset --dry-run

# Atomically import all records and run row-level reconciliation
python -m scripts.import_dataset --apply
```

## Running the Backend

Start the development server from `backend/`:

```powershell
uvicorn app.main:app --reload
```

- **Health & DB Readiness:** `http://127.0.0.1:8000/health`
- **Lightweight Liveness:** `http://127.0.0.1:8000/health/live`
- **Swagger UI:** `http://127.0.0.1:8000/docs`
- **OpenAPI Schema:** `http://127.0.0.1:8000/openapi.json`

## Running Tests

Run the automated test suite from `backend/`:

```powershell
pytest -v
```
