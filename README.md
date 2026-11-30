# Marketing Management Portal Backend (`internal_portal_marketing_back`)

Reference enterprise boilerplate backend providing a turnkey foundation for ZenaTech internal portals. Built on **FastAPI**, **PostgreSQL** (`asyncpg`), **FastMCP**, **Microsoft Entra ID OAuth 2.0**, **PBAC (Permission-Based Access Control)**, and zero-CPU **Server-Sent Events (SSE)**.

---

## System Architecture Diagram

```mermaid
flowchart TD
    subgraph ClientLayer [Client Consumers]
        FrontApp["Marketing Frontend (web :5180 / mobile)"]
        MCPClient[MCP AI Agents & Inspectors]
        ThirdParty[External REST Integrations]
    end

    subgraph APIGateway [FastAPI HTTP Engine :8010]
        CORS[CORS & Security Headers Middleware]
        RateLimit[In-Memory Sliding-Window Rate Limiter]
        AuthRouter[Auth & Microsoft SSO Router]
        RBACRouter[Users, Roles & PBAC Router]
        LogRouter[System & Audit Log Router]
        NotifRouter[Real-Time SSE Event Stream]
        ObsRouter[Health Checks & Telemetry]
        MCPEndpoint[FastMCP Protocol Server /mcp]
    end

    subgraph CoreServices [Service Layer]
        AuthService[Auth & Token Lifecycle Service]
        RBACService[Granular PBAC Authorization Engine]
        CacheService[L1 In-Memory Cache + PostgreSQL NOTIFY]
        AuditService[Audit Log & Action Differ]
        NotificationService[SSE Event Broadcaster & Queue]
        GeminiService[Google Gemini AI Integration]
    end

    subgraph DataPersistence [Database & State Layer]
        PG[(PostgreSQL asyncpg Connection Pool)]
        Alembic[Alembic Database Migration Engine]
    end

    FrontApp -->|REST API with HttpOnly Cookies| APIGateway
    FrontApp -->|Persistent EventSource Stream| NotifRouter
    MCPClient -->|Streamable HTTP /mcp| MCPEndpoint
    ThirdParty -->|Bearer Token API| APIGateway

    APIGateway --> RateLimit
    RateLimit --> CoreServices
    CoreServices --> CacheService
    CoreServices --> PG
    CacheService <-->|NOTIFY / LISTEN| PG
```

---

## Technologies & System Specifications

| Category | Technology | Description |
| :--- | :--- | :--- |
| **Framework & Engine** | [FastAPI](https://fastapi.tiangolo.com/), [Uvicorn](https://www.uvicorn.org/) | High-concurrency ASGI web framework running on port `8010` |
| **Language** | Python 3.12+ | Strongly typed with Pydantic v2 schemas and async event loops |
| **Database & Pooling** | [PostgreSQL](https://www.postgresql.org/), [asyncpg](https://github.com/MagicStack/asyncpg) | Direct binary wire protocol, synchronous pool manager `get_pool()`, atomic `UNNEST` batch queries |
| **Database Migrations**| [Alembic](https://alembic.sqlalchemy.org/) | Declarative schema revision management |
| **Model Context Protocol**| [FastMCP](https://github.com/jlowin/fastmcp), `mcp` SDK | Streamable HTTP endpoint (`/mcp`) exposing tools to Claude and Gemini AI agents |
| **Real-Time Streaming**| [Server-Sent Events (SSE)](https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events) | Event-driven async queues with 30s lightweight keepalive pings and automatic reconnect |
| **Authentication & SSO**| `Authlib`, `PyJWT`, `passlib`, `bcrypt` | Microsoft Entra ID (Azure AD) OAuth 2.0 PKCE and secure HttpOnly cookie sessions |
| **Authorization (PBAC)**| Custom PBAC Matrix | User -> Roles -> Group Actions (`VIEW`, `CREATE`, `EDIT`, `DELETE`) & Route Method Policies |
| **AI Integration** | [Google GenAI SDK](https://github.com/google/generative-ai-python) (`google-genai`) | Automated summaries, query expansion, and document insights |
| **Rate Limiting & Security**| Sliding Window Counter | Per-IP and per-user window throttling protecting sensitive auth routes |

---

<!-- project-structure:start -->
## Project Structure

```text
server.py             # FastAPI app: startup/shutdown, middleware, router registration
tools/                # HTTP routers (FastAPI APIRouter), grouped by feature
  shared/             # Auth, roles and permissions, logs, health/observability and search, plus shared marketing domain routes: demos, spend lines, cost sheet imports
    auth_router.py, demo_router.py, import_router.py
    log_router.py, observability.py, rbac_router.py
    search.py, spend_router.py
  notifications/      # Notifications and messaging (SSE, RabbitMQ, MQTT, cross-portal events)
    notification_router.py
  ads/                # Paid ads overview and uploads, Google/Microsoft Ads clients and sync, ad platform OAuth
    ads_router.py, google_ads_router.py, microsoft_ads_router.py
    oauth_router.py
  budgets/            # Marketing budgets and budget spreadsheet uploads
    budget_router.py
  events/             # Event management (team, travel) and the Events Overview (spend, results, ROI)
    event_management_router.py
  initiatives/        # Initiatives (CRUD, summary, owners), activity feed and bulk event budget uploads
    initiative_router.py
  microsoft_graph/    # Microsoft Graph (Entra users/org) client and background sync
    graph_router.py
  navan/              # Navan booking API client, demo bookings and the Navan cost sync into event spend
    navan_router.py
  performance/        # Results per month, success settings, scale-or-cut decisions and the performance view
    performance_router.py
  reference_data/     # Marketing reference lists (brands, channels, funnel stages, KPIs), cached
    reference_data_router.py
services/             # Business logic, grouped by feature
  shared/             # Used by several features: auth, RBAC, caching, logging, audit, security
                      # plus core marketing domain used across features: initiatives, spend lines,
                      # ads results, demos, spreadsheet import parsing/cost sheets, travel cost rules
    ads_service.py, audit_service.py, auth_service.py
    cache_service.py, cost_sheet_import_service.py, demo_service.py
    import_parsing.py, initiative_metrics.py, initiative_service.py
    logging_service.py, rbac_service.py, service_security_policy.py
    spend_service.py, travel_cost_rules.py
  ai/                 # Gemini clients, assistant chat, guardrails, tracing, semantic cache, usage limits
    ai_guardrails.py, ai_observability.py, ai_usage_service.py
    assistant_chat_service.py, gemini_service.py, model_router.py
    semantic_cache.py
  notifications/      # Notifications and messaging (SSE, RabbitMQ, MQTT, cross-portal events)
    mqtt_presence.py, notification_service.py, rabbitmq_service.py
  ads/                # Paid ads overview and uploads, Google/Microsoft Ads clients and sync, ad platform OAuth
    ad_platform_sync.py, ads_import_service.py, ads_overview_service.py
    google_ads_client.py, google_ads_mock_data.py, google_ads_sync_job.py
    microsoft_ads_client.py, microsoft_ads_mock_data.py, microsoft_ads_sync_job.py
    oauth_connection_service.py, token_crypto_service.py
    oauth_adapters/ (package): base.py, google_ads.py, linkedin_ads.py, meta_ads.py, microsoft_ads.py, social_adapters.py
  budgets/            # Marketing budgets and budget spreadsheet uploads
    budget_import_service.py, budget_service.py
  events/             # Event management (team, travel) and the Events Overview (spend, results, ROI)
    event_management_service.py, event_performance_service.py
  initiatives/        # Initiative activity feed and bulk event budget uploads
    event_budget_import_service.py, initiative_activity_service.py
  microsoft_graph/    # Microsoft Graph (Entra users/org) client and background sync
    graph_service.py, graph_sync_job.py
  navan/              # Navan booking API client, demo bookings and the Navan cost sync into event spend
    navan_cost_sync_job.py, navan_demo_service.py, navan_service.py
  performance/        # Results per month, success settings, scale-or-cut decisions and the performance view
    performance_service.py
  reference_data/     # Marketing reference lists (brands, channels, funnel stages, KPIs), cached
    reference_data_service.py
models/               # Pydantic request/response models, grouped by feature
  shared/             # Used by several features: users, roles, permissions, common types
                      # plus the shared marketing domain: initiatives, channel details, spend lines,
                      # demos, cost sheet imports
    channel_details_model.py, demo_model.py, import_model.py
    initiative_model.py, rbac_model.py, spend_model.py
  notifications/      # Notifications and messaging (SSE, RabbitMQ, MQTT, cross-portal events)
    notification_model.py
  ads/                # Paid ads overview and uploads, Google/Microsoft Ads clients and sync, ad platform OAuth
    ads_model.py, google_ads_model.py, microsoft_ads_model.py
    oauth_connection_model.py
  budgets/            # Marketing budgets and budget spreadsheet uploads
    budget_model.py
  events/             # Event management (team, travel) and the Events Overview (spend, results, ROI)
    event_management_model.py, event_performance_model.py
  initiatives/        # Initiative activity feed and bulk event budget uploads
    event_budget_import_model.py
  navan/              # Navan booking API client, demo bookings and the Navan cost sync into event spend
    navan_model.py
  performance/        # Results per month, success settings, scale-or-cut decisions and the performance view
    performance_model.py
  reference_data/     # Marketing reference lists (brands, channels, funnel stages, KPIs), cached
    reference_data_model.py
mcp_tools/            # MCP server: registry, middleware, prompts; tools grouped by feature
    __init__.py (registry), middleware.py, prompts.py
  shared/             # Tools for several features: permissions and account lookups
    permissions.py
postgresql_db/        # database.py (asyncpg pool), schema_metadata.py, table scripts in schemas/
  schemas/            # setup_<feature>_schema.py: CREATE TABLE / migrations per feature
    notifications_schema.py, setup_ai_observability_schema.py, setup_graph_sync_schema.py
    setup_pbac_schema.py
alembic/              # Database migrations
scripts/              # Dev/ops scripts (seed, reset, pull prod data)
docs/                 # Longer design and integration docs
```

### Where new code goes

* **New feature `<x>`:** logic in `services/<x>/`, endpoints in `tools/<x>/<x>_router.py`, models in `models/<x>/`, MCP tools in `mcp_tools/<x>/` (register them in `mcp_tools/__init__.py`), tables in `postgresql_db/schemas/setup_<x>_schema.py` (run with `python -m postgresql_db.schemas.setup_<x>_schema`).
* **Code two or more features use** goes in the `shared/` folder of that layer (or `ai/`, `notifications/` when it fits there). A feature folder must not import another feature's folder; move the common piece to `shared/` instead.
* **No loose files** at the root of `tools/`, `services/` or `models/`. In `mcp_tools/` only the registry (`__init__.py`), `middleware.py` and `prompts.py` sit at the root.
* **Imports are absolute** (`from services.shared.auth_service import ...`). Feature folders are namespace packages with no `__init__.py`, like the rest of the repo (the one exception is the existing `services/ads/oauth_adapters/` package).
* **When you move a module,** update every import, `mock.patch("...")` string, `python -m` command (CI, scripts) and doc path, and fix any `__file__`-relative path in it (one more folder deep means one more `dirname`).
<!-- project-structure:end -->

---

## API Endpoints Overview

| Method | Endpoint | Description | Auth Required |
| :--- | :--- | :--- | :--- |
| `GET` | `/health/live` | Container liveness probe | No |
| `POST` | `/api/auth/microsoft/login` | Initiate Microsoft Entra SSO | No |
| `GET` | `/api/auth/me` | Current session user & permission list | Yes |
| `POST` | `/api/auth/logout` | Clear session cookie | Yes |
| `GET` | `/api/configuration/users` | List portal users with pagination & search | `USERS:VIEW` |
| `POST` | `/api/configuration/users` | Create new portal user | `USERS:CREATE` |
| `GET` | `/api/configuration/roles` | List all configured roles and hierarchies | `ROLES:VIEW` |
| `PUT` | `/api/configuration/roles/{id}` | Update role permissions | `ROLES:EDIT` |
| `GET` | `/api/notifications/stream` | Real-time SSE event stream | Yes |
| `GET` | `/api/logs` | Query audit log trail and system events | `LOGS:VIEW` |
| `POST` | `/mcp` | FastMCP tool execution endpoint | Authenticated |

---

## Local Development & Setup

### Quick start with Docker (recommended)
Everything runs in Docker: no Python install needed. `docker compose` starts the local database, creates the tables (a new
database) or applies new migrations, then starts the API with hot reload.
```powershell
copy .env.example .env      # first time only (Linux/macOS: cp); add your email to INITIAL_SUPER_ADMIN_EMAILS
docker compose up -d --build
docker compose logs -f api  # wait for "Application startup complete", then Ctrl+C
```
* API: http://localhost:8010 (health check: http://localhost:8010/health/live). Database: `127.0.0.1:3009` (see DataGrip below).
* The API always uses the local database: compose overrides `DATABASE_URL` from `.env`, so a local run never touches production.
* Code changes apply on save (the code is mounted into the container). Rebuild with `docker compose up -d --build` only after `requirements.txt` changes.
* After editing `.env`, run `docker compose up -d --force-recreate api` (a restart keeps the old values).
* RabbitMQ and MQTT are expected on this machine. If you don't already run them for another portal: `docker compose --profile messaging up -d`.
* Real data instead of an empty database: see [Copying Production into the Local Database](#4-copying-production-into-the-local-database-one-way).
* Stop: `docker compose down`. Start again: `docker compose up -d`. Delete the local database too: `docker compose down -v`.

### Google marketing reader: add your company account

The backend uses Application Default Credentials (ADC) from the person running it
and impersonates `automations-reader@zt-marketing-ops.iam.gserviceaccount.com`.
There is no Google account connection button on the website, and no web OAuth client
is required for this local setup. The Google sign-in happens on the backend host,
not in each website user's browser.

**Access prerequisite:** use your own active `@zenatech.com` Google account, already
granted **Service Account Token Creator** on the reader service account. If it is
already authorized, you can complete these steps without contacting the project
manager. Signing in does not grant this permission: a new, unauthorized account
must have it granted by an authorized administrator. No project-level role or
service-account key file is needed for normal reader use.

1. Install the [Google Cloud CLI](https://docs.cloud.google.com/sdk/docs/install-sdk)
   if it is not installed, then open a new terminal.
2. Run both commands and choose your individual company account in each browser
   prompt. The first signs in the CLI; the second provides Python's credentials:

   ```cmd
   gcloud auth login
   gcloud auth application-default login
   ```

   Finish with the message `Credentials saved to file`. Do not create or select
   an unrelated personal Cloud project just to use this reader. A missing quota
   project warning is separate from a failed sign-in; address it with Marketing
   Operations only if the actual report request fails because of quota/API setup.
3. Choose how you run the backend:

   **Local Docker, Windows Command Prompt**, from this repository:

   ```cmd
   set "GOOGLE_READER_ADC_PATH=%APPDATA%\gcloud\application_default_credentials.json"
   docker compose -f docker-compose.yml -f docker-compose.google-reader.yml up -d --build api
   ```

   **PowerShell:** use this environment assignment instead, then the same Compose command:

   ```powershell
   $env:GOOGLE_READER_ADC_PATH = "$env:APPDATA\gcloud\application_default_credentials.json"
   ```

   **Linux/macOS:** export the existing ADC file's absolute path (normally under
   `~/.config/gcloud/`) as `GOOGLE_READER_ADC_PATH`, then use the same Compose command.
   The override mounts only that file, read-only, into the API container. Missing
   files fail instead of becoming directories. Keep both Compose `-f` arguments on
   subsequent commands for this setup; starting with only the base file removes
   the credential mount.

   **Native Python:** install `requirements.txt` in the backend virtual environment.
   Google's library discovers gcloud's standard ADC location automatically. A custom
   `GOOGLE_APPLICATION_CREDENTIALS` value overrides discovery; remove a stale value
   if you intend to use the account you just signed in with.
4. Verify reader access without printing or saving a token:

   ```cmd
   python -c "import asyncio; from services.shared.core.google_reader_auth_service import get_reader_access_token; asyncio.run(get_reader_access_token('ga4')); print('Reader access confirmed')"
   ```

   Use the backend virtual environment's Python. For Docker, prefix that command
   with `docker compose -f docker-compose.yml -f docker-compose.google-reader.yml exec api`.
   The helper also accepts `gsc` and `ads`. Successful token issuance confirms
   impersonation; individual reports still depend on the reader's source permissions.
5. Open the portal, sign in with Microsoft, and go to **Campaigns & initiatives ?
   Paid Search ? Performance and context**. Select a brand and dates, then load reports.
   Your portal role needs `INITIATIVES_VIEW`.

**Switching the backend to another company account:** run
`gcloud auth application-default login` again and explicitly select the other
approved account. Then restart the native backend, or recreate Docker's API with
both Compose files and `--force-recreate api`, to clear cached tokens and pick up
any replaced credential file. `gcloud auth list` shows the CLI account, which is
not necessarily the separate ADC account; the reader check above tests the
credentials Python actually uses. Never paste access tokens or the ADC file into
chat. For `getAccessToken` permission failures, confirm the ADC account and reader
Token Creator grant. For expired/revoked credentials, repeat ADC sign-in.

**Who gets website access?** This configures one Google identity per backend
instance. Website users sign in to the portal with Microsoft and permitted roles
can view reports fetched by that backend identity. They do not connect a separate
Google account through the website. Switching the backend credentials changes the
Google identity for everyone using that instance. Someone with only the source
code has no Google access without valid, authorized credentials.

Credentials stay outside Git and Docker images. Only their file path is configured;
account passwords and access tokens are not added to `.env`. The optional
`GOOGLE_READER_SERVICE_ACCOUNT` setting identifies the reader, not a secret.
Temporary source-scoped tokens stay in memory and refresh automatically, off the
API event loop. Their one-hour lifetime does not limit how long downloaded data
can be viewed. Saved sign-in can still expire or be revoked.

For details, see Google's [local ADC setup](https://docs.cloud.google.com/docs/authentication/set-up-adc-local-dev-environment)
and [service-account impersonation permissions](https://docs.cloud.google.com/docs/authentication/use-service-account-impersonation).

### Google reports in Paid Search

The **Performance and context** tab supports the eight approved brands, GA4 daily
sessions/key events, Search Console totals and up to 20 queries, and Google Ads
performance. Google Ads covers paid results; GA4 covers overall website activity;
Search Console is organic search context. These last two sources are not filtered
to paid-search visitors. Missing Ads accounts and successful empty reports are
shown separately from errors. Other Dashboard figures remain labeled as sample data.

The authenticated endpoints are `GET /api/marketing/google/brands` and
`GET /api/marketing/google/report?brand=daas&date_from=2026-11-15&date_to=2026-11-21`.
Both require `INITIATIVES_VIEW`. Date ranges must be in the past and cover at most
366 days; the default ends four days ago to allow for Search Console lag. GA4 and
Search Console exclude Pakistan and the Philippines; Ads cost has no country
exclusions. Each source's time zone and Ads account currency are retained. Google
key events and ad conversions are not automatically CRM leads.

Reports and sync history are stored in PostgreSQL, per brand, date range and source.
**Load reports** shows the saved data immediately and starts a background refresh
when the last attempt is at least 60 minutes old. A first visit shows a pending
state until the first refresh completes. **Refresh data** requests an earlier
refresh, requires `INITIATIVES_UPDATE`, and allows at most one attempt per minute
for the same report. Viewing reports and history requires `INITIATIVES_VIEW`.

A failed source refresh preserves its last successful rows, totals and timestamp;
other sources can still update. The page labels stale data, shows safe errors and
provides the latest ten sync attempts. Successful empty reports replace older data.
Stored data survives API/container restarts. PostgreSQL locks prevent duplicate
refreshes across workers; interrupted attempts are recorded and can retry after
three minutes. These reports remain separate from the Google Ads OAuth integrations.

Apply the migration to the intended database before starting the updated API:

```bash
alembic upgrade head
# Local Docker alternative:
docker compose exec api alembic upgrade head
```

Enable unattended refreshes in the backend environment:

```env
GOOGLE_REPORTS_SYNC_ENABLED=true
GOOGLE_REPORTS_SYNC_INTERVAL_MINUTES=1440
# Blank selects every configured brand; alternatively use codes such as daas,zenadrone.
GOOGLE_REPORTS_SYNC_BRANDS=
GOOGLE_REPORTS_LOOKBACK_DAYS=7
GOOGLE_REPORTS_CACHE_MINUTES=60
```

The scheduler checks on startup and every five minutes, refreshing due reports
daily by default. It covers each selected brand's rolling seven-day window ending
four days ago, plus up to 32 recently viewed windows from the last 30 days.
Manual, on-demand and scheduled attempts share the same stored timing and locks.
Scheduling defaults to disabled until explicitly enabled. Restart/recreate the API
after changing these settings; keep its existing authorized ADC file mounted
read-only. Authentication failures remain visible in history and retain saved data.
The scheduler runs inside the API, so the API must stay running for refreshes.

Additional endpoints are `POST /api/marketing/google/refresh` (202 Accepted) and
`GET /api/marketing/google/history`, using the same brand/date query parameters as
the report endpoint. History accepts `limit=1..100` (default 10).

The steps below are for running the API outside Docker, from a Python virtual environment.

### 1. Python Environment Setup
Use **Python 3.12** (production and CI run 3.12). Newer versions such as 3.14 break the compiled dependencies, so name the version explicitly:
```bash
# On Windows (Python launcher):
py -3.12 -m venv venv
venv\Scripts\activate
# On Linux / WSL:
python3.12 -m venv venv
source venv/bin/activate
```

### 2. Install Dependencies
```bash
pip install -r requirements.txt
```

### 3. Environment Variables (.env)
```env
PORT=8010
FRONTEND_URL=http://localhost:5180
DATABASE_URL=postgresql://postgres:postgres@localhost:3009/marketing_portal_dev
DATABASE_SSL=false
# Production (Supabase): only read by scripts/pull_prod_to_local and run by scripts/setup_prod_db.py
PROD_DATABASE_URL=postgresql://user:password@your-project.pooler.supabase.com:5432/postgres
PROD_DATABASE_SSL=true
SESSION_SECRET=your-32-byte-secret-key-goes-here
MICROSOFT_CLIENT_ID=your-azure-ad-client-id
MICROSOFT_CLIENT_SECRET=your-azure-ad-client-secret
MICROSOFT_TENANT_ID=common
GEMINI_API_KEY=your-gemini-api-key
```

### 4. Run Development Server
Or directly via Uvicorn (with `--timeout-graceful-shutdown 2` to release port 8010 cleanly on exit):
```bash
uvicorn server:app --host 0.0.0.0 --port 8010 --reload --timeout-graceful-shutdown 2
```
Open API docs at `http://localhost:8010/docs`.


## Local Database (Docker), DataGrip & Migrations

Each project in the ZenaTech ecosystem runs an isolated local PostgreSQL container mapped to a dedicated 3000-series host port to prevent port collisions.

### 1. Local Database Configuration
* **Container Name**: `marketing_db_local`
* **Host Port**: `localhost:3009` (mapped to internal PostgreSQL 5432)
* **Database Name**: `marketing_portal_dev`
* **User / Password**: `postgres` / `postgres`
* **Connection String**: `postgresql://postgres:postgres@localhost:3009/marketing_portal_dev`

### 2. Managing the Local Database
```bash
# Start local database container
docker compose up -d db

# Stop local database container
docker compose down
```
### 3. Connecting in DataGrip
1. Create a new **PostgreSQL** Data Source in DataGrip.
2. Settings:
   * **Host**: `localhost`
   * **Port**: `3009`
   * **Database**: `marketing_portal_dev`
   * **User**: `postgres`
   * **Password**: `postgres`
3. Click **Test Connection** and apply.

### 4. Copying Production into the Local Database (one way)
The app, tests and seed scripts always run on the local database (`DATABASE_URL`). To make local match production:
```powershell
.\scripts\pull_prod_to_local.ps1
```
* **One way:** production (`PROD_DATABASE_URL`) is only read with `pg_dump`; nothing local is ever written back.
* Copies the app's tables (the `public` schema), replaces the local database with them, then runs `alembic upgrade head` so migrations on your branch that production doesn't have yet are applied on top.
* Everything local is replaced, including test and sample data.
* The local container runs the same Postgres major version as production (17), which `pg_dump` needs.
* Schema changes reach production only through migrations: `scripts/setup_prod_db.py` (backs up first).

### 5. Creating Schema Changes & Migrations (PR Workflow)
When making table or column changes on a new branch:

1. **Create and Switch to Your New Feature Branch**:
   ```bash
   git checkout -b feature/your-feature-name
   ```

2. **Sync Live Data into Local DataGrip (Optional / Recommended)**:
   ```powershell
   .\scripts\pull_prod_to_local.ps1
   ```
   *(Copies production's current rows into your local Docker DB on port 3009, one way, so you can build and test queries with actual data).*

3. **Update Code Schema**:
   Edit `postgresql_db/schema_metadata.py` to add or modify columns/tables.

4. **Auto-Generate Migration Diff**:
   ```bash
   alembic revision --autogenerate -m "describe changes"
   ```
   Alembic inspects your local database and writes a versioned migration in `alembic/versions/` containing **only the differences**.

5. **Apply & Test Locally**:
   ```bash
   alembic upgrade head
   ```
   Verify your changes and tables in DataGrip on `127.0.0.1:3009` with your test data.

6. **Submit in PR**:
   Commit and push:
   * `postgresql_db/schema_metadata.py`
   * `alembic/versions/<revision_id>_*.py`
   *(Local test data stays on your machine; only the table structure diff is merged to production!)*

### 6. Disposable Database Reset
To tear down and recreate your local container from scratch to match the current branch:
```powershell
.\scripts\reset_local_db.ps1
```
* Run it by hand when you want an empty database; nothing runs it automatically (it would wipe local data on every branch switch).
* Built-in safety guards immediately block resets if `DATABASE_URL` points to a remote host.



