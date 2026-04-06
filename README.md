# Web Softphone

Web-based softphone with FastAPI backend and Next.js frontend, integrating with Asterisk via ARI.

## Quick Start

### Backend

```bash
cd backend
# Install uv if not available: curl -LsSf https://astral.sh/uv/install.sh | sh
uv venv && source .venv/bin/activate
uv pip install fastapi "uvicorn[standard]" httpx pydantic pydantic-settings
uvicorn app.main:app --reload --port 8000
```

### Frontend

```bash
cd frontend
cp .env.local.example .env.local
npm install
npm run dev
```

Open http://localhost:3000

### Run Backend Tests

```bash
cd backend
source .venv/bin/activate
uv pip install pytest pytest-asyncio respx
python -m pytest tests/ -v
```

## Architecture

- **Backend** (`/backend`): FastAPI, Asterisk ARI connectivity via httpx
- **Frontend** (`/frontend`): Next.js App Router, CSS Modules
- Frontend calls `/api/*` routes (same-origin proxy), never calls FastAPI directly

## Asterisk ARI Setup

Ensure ARI is enabled on your Asterisk server:

1. Enable `res_ari` module
2. Configure `ari.conf` with a user
3. Configure `http.conf` to enable the HTTP server (default port 8088)

## Notes

- Settings are stored in-memory (lost on backend restart)
- No authentication on the backend (local development only)
- Phone page is UI-only (no SIP/WebRTC yet)
