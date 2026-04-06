# Implementation Plan: Web Softphone Init (FastAPI + Next.js)

## Task Type
- [x] Fullstack (Parallel)

---

## Architecture Decisions

### ADR-001: ARI over AMI for Asterisk Connectivity
- **Context**: Need to verify Asterisk connectivity from async Python.
- **Decision**: Use ARI (`GET /ari/asterisk/info`) via `httpx.AsyncClient`.
- **Rationale**: HTTP-native, fully async, no custom protocol parsing, clean error mapping via HTTP status codes. `respx` enables full unit testing without a real Asterisk.
- **Rejected**: AMI via asyncio streams (custom line-protocol parser, no maintained async library).

### ADR-002: Repository Pattern for Settings
- **Context**: In-memory now, database later.
- **Decision**: `AbstractSettingsRepository` ABC with async `get()`/`save()` + `InMemorySettingsRepository`.
- **Rationale**: One 15-line ABC. Zero route/service changes when persistence added later.

### ADR-003: No API Versioning
- **Decision**: Flat routes (`/health`, `/settings`, `/connect/test`). No `/api/v1/`.
- **Rationale**: YAGNI. One consumer (our frontend). Retrofit versioning later is trivial.

### ADR-004: CSS Modules + Custom Properties
- **Decision**: CSS Modules for scoping, CSS custom properties in `globals.css` for design tokens.
- **Rationale**: Zero runtime cost, zero extra dependencies, native to Next.js.

### ADR-005: React useState Only
- **Decision**: No state library. `useState` for both pages.
- **Rationale**: Two pages, no shared state. YAGNI.

### ADR-006: Next.js API Route Proxy Layer (CRITICAL)
- **Decision**: Frontend components call `/api/*` on same origin. Next.js Route Handlers proxy to FastAPI server-side. `FASTAPI_BASE_URL` is server-only (NO `NEXT_PUBLIC_` prefix).
- **Rationale**: Prevents exposing backend URL to browser, enables server-side error normalization, consistent with requirement "no direct frontend → backend calls".

### ADR-007: Consistent Error Envelope
- **Decision**: All responses: `{"success": bool, "data": T | null, "error": string | null}`
- **Rationale**: Single parsing path on both frontend and backend. Typed generics.

---

## File Tree

```
softphone/
├── backend/
│   ├── pyproject.toml
│   ├── .env.example
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py                        # FastAPI app, CORS, exception handlers
│   │   ├── config.py                      # pydantic-settings BaseSettings
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── api_response.py            # ApiResponse envelope
│   │   │   └── asterisk_settings.py       # AsteriskSettings + masked repr
│   │   ├── repositories/
│   │   │   ├── __init__.py
│   │   │   ├── abstract_settings.py       # AbstractSettingsRepository ABC
│   │   │   └── in_memory_settings.py      # InMemorySettingsRepository
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   └── asterisk.py                # AsteriskService.test_connection()
│   │   └── routes/
│   │       ├── __init__.py
│   │       ├── health.py                  # GET /health
│   │       ├── settings.py                # GET /settings, PUT /settings
│   │       └── connect.py                 # POST /connect/test
│   └── tests/
│       ├── __init__.py
│       ├── conftest.py
│       ├── test_health.py
│       ├── test_settings.py
│       └── test_connect.py
│
├── frontend/
│   ├── package.json
│   ├── next.config.ts
│   ├── tsconfig.json
│   ├── .env.local.example                 # FASTAPI_BASE_URL=http://localhost:8000
│   └── src/
│       ├── app/
│       │   ├── layout.tsx                 # Root layout, nav, globals import
│       │   ├── globals.css                # CSS custom properties, resets
│       │   ├── page.tsx                   # Redirect → /settings
│       │   ├── settings/
│       │   │   ├── page.tsx               # Settings page shell
│       │   │   └── page.module.css
│       │   ├── phone/
│       │   │   ├── page.tsx               # Phone page shell
│       │   │   └── page.module.css
│       │   └── api/
│       │       ├── settings/
│       │       │   └── route.ts           # GET + PUT → proxy to FastAPI /settings
│       │       └── connect/
│       │           └── test/
│       │               └── route.ts       # POST → proxy to FastAPI /connect/test
│       ├── components/
│       │   ├── settings/
│       │   │   ├── SettingsForm.tsx        # "use client" — form with state
│       │   │   ├── SettingsForm.module.css
│       │   │   ├── StatusBanner.tsx        # Success/error display
│       │   │   └── StatusBanner.module.css
│       │   └── phone/
│       │       ├── PhonePage.tsx           # "use client" — top-level phone state
│       │       ├── PhonePage.module.css
│       │       ├── DialDisplay.tsx         # Read-only number display
│       │       ├── DialPad.tsx             # 4x3 CSS Grid of DialKey buttons
│       │       ├── DialPad.module.css
│       │       ├── DialKey.tsx             # Single dial button
│       │       ├── DialKey.module.css
│       │       ├── CallControls.tsx        # Call + Hangup buttons
│       │       └── CallControls.module.css
│       ├── lib/
│       │   └── api/
│       │       ├── client.ts              # Base fetch wrapper → /api/* (same origin)
│       │       ├── settings.ts            # getSettings(), saveSettings()
│       │       └── connect.ts             # testConnection()
│       ├── types/
│       │   └── index.ts                   # ApiResponse<T>, SettingsPayload, etc.
│       └── constants/
│           └── dial-pad.ts                # DIAL_KEYS matrix
│
└── README.md
```

---

## Data Flow

### Settings Save
```
Browser (SettingsForm)
  → lib/api/settings.ts :: saveSettings(payload)
    → fetch PUT /api/settings (same origin)
      → Next.js Route Handler (app/api/settings/route.ts)
        → fetch PUT http://FASTAPI_BASE_URL/settings (server-side)
          → FastAPI routes/settings.py
            → repo.save(AsteriskSettings)
            → returns ApiResponse(success=true, data=settings.masked())
          ← 200 JSON
        ← normalized ApiResponse
      ← JSON to browser
    ← ApiResponse<SettingsResponse>
  → SettingsForm updates state, shows StatusBanner
```

### Connection Test
```
Browser (SettingsForm)
  → lib/api/connect.ts :: testConnection()
    → fetch POST /api/connect/test (same origin)
      → Next.js Route Handler (app/api/connect/test/route.ts)
        → fetch POST http://FASTAPI_BASE_URL/connect/test (server-side)
          → FastAPI routes/connect.py
            → repo.get() → AsteriskSettings (or 400 if None)
            → AsteriskService(settings).test_connection()
              → httpx GET http://{host}:{port}/ari/asterisk/info
              ← ConnectionResult(connected, version, error)
            → ApiResponse(success=true, data=result)
          ← 200 JSON
        ← normalized ApiResponse
      ← JSON to browser
    ← ApiResponse<ConnectionResult>
  → SettingsForm shows connection status in StatusBanner
```

---

## API Contract

### Backend (FastAPI, port 8000)

| Method | Path | Request Body | Success Response | Error Response |
|--------|------|-------------|-----------------|----------------|
| GET | `/health` | — | `{success: true, data: {status: "ok"}}` | — |
| GET | `/settings` | — | `{success: true, data: {host, port, username, password: "***"} \| null}` | — |
| PUT | `/settings` | `{host, port?, username, password}` | `{success: true, data: {host, port, username, password: "***"}}` | `422: {success: false, error: "..."}` |
| POST | `/connect/test` | — | `{success: true, data: {connected: bool, asterisk_version?, error?}}` | `400: {success: false, error: "No settings configured"}` |

### Frontend API Routes (Next.js, port 3000)

| Method | Path | Proxies To |
|--------|------|-----------|
| GET | `/api/settings` | `GET FASTAPI_BASE_URL/settings` |
| PUT | `/api/settings` | `PUT FASTAPI_BASE_URL/settings` |
| POST | `/api/connect/test` | `POST FASTAPI_BASE_URL/connect/test` |

---

## Key Interfaces

### Backend

```python
# models/asterisk_settings.py
class AsteriskSettings(BaseModel):
    host: str
    port: int = Field(default=8088, ge=1, le=65535)
    username: str
    password: str

    def masked(self) -> dict: ...  # password → "***"
    def __repr__(self) -> str: ... # never shows password

# repositories/abstract_settings.py
class AbstractSettingsRepository(ABC):
    async def get(self) -> AsteriskSettings | None: ...
    async def save(self, settings: AsteriskSettings) -> AsteriskSettings: ...

# services/asterisk.py
@dataclass(frozen=True)
class ConnectionResult:
    connected: bool
    asterisk_version: str | None = None
    error: str | None = None

class AsteriskService:
    def __init__(self, settings: AsteriskSettings) -> None: ...
    async def test_connection(self) -> ConnectionResult: ...
```

### Frontend

```typescript
// types/index.ts
interface ApiResponse<T> { success: boolean; data: T | null; error: string | null }
interface SettingsPayload { host: string; port: number; username: string; password: string }
interface ConnectionResult { connected: boolean; asterisk_version?: string; error?: string }

// lib/api/client.ts — calls /api/* on same origin, returns ApiResponse<T>
// lib/api/settings.ts — getSettings(), saveSettings(payload)
// lib/api/connect.ts — testConnection()
```

---

## Risk Register

| # | Risk | Severity | Mitigation |
|---|------|----------|------------|
| 1 | **No auth on FastAPI** — anyone reaching port 8000 can read/overwrite Asterisk credentials | HIGH | Acceptable for local dev. Add shared secret auth before any network exposure. Document as hard prerequisite for production. |
| 2 | **In-memory settings lost on restart** | MEDIUM | Expected Phase 1 behavior. Repository pattern makes adding SQLite a single-class swap. |
| 3 | **ARI not enabled on target Asterisk** — connection always fails | MEDIUM | Return specific error messages distinguishing "connection refused" from "auth failed". Include Asterisk ARI setup steps in README. |
| 4 | **CORS misconfiguration in production** | MEDIUM | Set `CORS_ORIGINS` via env var, not hardcoded. Default `http://localhost:3000` for dev only. |
| 5 | **Credential logging** — password leaks into logs/tracebacks | HIGH | `AsteriskSettings.__repr__` masks password. Never log full settings objects. Never log request bodies containing password. |

---

## Implementation Steps

### Phase 1: Backend Foundation

#### Step 1 — Project scaffolding + health endpoint
- Create `backend/pyproject.toml` with dependencies: `fastapi`, `uvicorn[standard]`, `httpx`, `pydantic-settings`; dev: `pytest`, `pytest-asyncio`
- Create `app/main.py`: FastAPI app factory, CORS middleware (`CORS_ORIGINS` from env, default `http://localhost:3000`), global exception handlers
- Create `app/config.py`: `BaseSettings` with `cors_origins`, `host`, `port`
- Create `app/routes/health.py`: `GET /health` → `{success: true, data: {status: "ok"}}`
- Create `tests/conftest.py` with `AsyncClient` fixture
- Create `tests/test_health.py`
- **Validate**: `pytest` passes, `uvicorn app.main:app` starts, `curl /health` returns expected JSON

#### Step 2 — Models and repository
- Create `app/models/api_response.py`: `ApiResponse` generic envelope
- Create `app/models/asterisk_settings.py`: `AsteriskSettings` with `masked()` and safe `__repr__`
- Create `app/repositories/abstract_settings.py`: ABC
- Create `app/repositories/in_memory_settings.py`: implementation
- Create `tests/test_settings.py` (repo unit tests: save, get, get-when-empty)
- **Validate**: `pytest` passes

#### Step 3 — Settings routes
- Create `app/routes/settings.py`: `GET /settings`, `PUT /settings`
- Wire dependency injection: `get_settings_repo()` singleton via `Depends()`
- Integration tests: save then retrieve, retrieve when empty, validation error on bad input, password masked in GET response
- **Validate**: `pytest` passes, manual curl test

#### Step 4 — Asterisk service + connection test route
- Create `app/services/asterisk.py`: `AsteriskService` with `test_connection()` using `httpx`
- Create `app/routes/connect.py`: `POST /connect/test`
- Tests with mocked httpx: success (200), timeout, connection refused, 401 unauthorized, no settings configured (400)
- **Validate**: `pytest` passes, all backend tests green

### Phase 2: Frontend

#### Step 5 — Next.js scaffolding + API client layer
- `npx create-next-app@latest frontend` with TypeScript, App Router, no Tailwind, `src/` directory
- Create `.env.local.example` with `FASTAPI_BASE_URL=http://localhost:8000`
- Create `src/types/index.ts` with all shared types
- Create `src/lib/api/client.ts`: base fetch wrapper calling `/api/*` on same origin
- Create `src/lib/api/settings.ts` and `src/lib/api/connect.ts`
- Create `src/app/globals.css` with CSS custom properties (colors, spacing, radius)
- **Validate**: `npm run dev` starts, `npm run build` succeeds

#### Step 6 — Next.js API route proxies
- Create `src/app/api/settings/route.ts`: GET + PUT proxy to `FASTAPI_BASE_URL/settings`
- Create `src/app/api/connect/test/route.ts`: POST proxy to `FASTAPI_BASE_URL/connect/test`
- Each route: validates env, sets timeout (8s), normalizes errors, never logs credentials
- **Validate**: Start both servers, curl Next.js `/api/settings` → proxies to FastAPI correctly

#### Step 7 — Settings page
- Create `src/components/settings/SettingsForm.tsx` ("use client"): form fields (host, port, username, password), Save + Test Connection buttons
- Create `src/components/settings/StatusBanner.tsx`: success/error/loading display with `aria-live`
- Create `src/app/settings/page.tsx`: server component shell rendering SettingsForm
- State: `useState` for `formValues`, `status` discriminated union (`idle | saving | testing | success | error`), `errorMessage`
- Disable both buttons when `status !== 'idle' && status !== 'success' && status !== 'error'` (prevent double-submit)
- CSS Modules for layout and styling
- **Validate**: Can save settings, see success banner, test connection, see result

#### Step 8 — Phone page (UI only)
- Create `src/constants/dial-pad.ts`: `DIAL_KEYS` matrix
- Create `src/components/phone/PhonePage.tsx` ("use client"): state owner (`dialedDigits`, `callState`)
- Create `src/components/phone/DialDisplay.tsx`: read-only `<output>` with `aria-live="polite"`
- Create `src/components/phone/DialPad.tsx` + `DialKey.tsx`: CSS Grid 3x4, `<button>` elements
- Create `src/components/phone/CallControls.tsx`: Call button (logs to console), Hangup button (`aria-disabled`)
- Keyboard support: `useEffect` keydown listener for `[0-9*#]` + Backspace
- Create `src/app/phone/page.tsx`: server component shell
- CSS Modules for all phone components
- **Validate**: Dial pad renders, clicking/typing digits appears in display, Call button responds, Hangup disabled

#### Step 9 — Navigation + polish
- Update `src/app/layout.tsx`: add simple nav bar with links to `/settings` and `/phone`
- Update `src/app/page.tsx`: redirect to `/settings`
- **Validate**: Full navigation works, both pages functional

---

## Validation Checklist

- [ ] Backend starts and `GET /health` returns `{success: true}`
- [ ] Settings can be saved via `PUT /settings` and retrieved via `GET /settings`
- [ ] Password is masked (`***`) in GET response
- [ ] `POST /connect/test` returns expected result (success or meaningful error)
- [ ] No settings → `POST /connect/test` returns 400 with clear message
- [ ] Frontend `npm run dev` starts successfully
- [ ] Frontend can save settings via `/api/settings` proxy
- [ ] Frontend displays connection test result
- [ ] No direct frontend → FastAPI calls (all go through Next.js `/api/*` routes)
- [ ] No sensitive data logged (password never in console/logs)
- [ ] Phone page dial pad works (click + keyboard)
- [ ] All backend tests pass with `pytest`
- [ ] `npm run build` succeeds (no TypeScript errors)
