# GRAM-SETU AI

**From Financial Assistance to Financially Sustainable Entrepreneurship.**

GRAM-SETU AI is a full-stack, AI-powered hyperlocal business intelligence and financial advisory platform for rural and semi-urban entrepreneurs. It combines market intelligence, explainable business recommendations, government-scheme-aware loan planning, quarterly repayment schedules, a multilingual voice/text advisor, bank-ready PDF feasibility reports, and institutional/admin dashboards.

> Transparency first: population, demand and competitor figures are never fabricated. Census of India 2011 population/household data is pulled from the official open API where a block or district matches; live OpenStreetMap data is used when available. Otherwise the app runs in a clearly labelled **demonstration mode**. AI output is advisory and is never an official loan approval.

---

## Stack

| Layer | Technology |
|---|---|
| Frontend | React 19, TypeScript, Vite 6, Tailwind CSS v4, shadcn/ui, Recharts, Leaflet / react-leaflet, Axios, react-hot-toast |
| Backend | FastAPI, SQLAlchemy 2.0, Pydantic v2, python-jose (JWT), bcrypt, fpdf2 |
| Database | SQLite (default, zero-config) · PostgreSQL + PostGIS (production) |
| AI | Anthropic Claude (server-side, grounded with project + rural-finance knowledge) · OpenAI-compatible fallback · deterministic rule-based fallback in EN / KN / HI |
| Maps | OpenStreetMap Nominatim + Overpass (live when network is available) |
| Population | Census of India 2011 official open API (live block/district lookup) |
| Bank connect | Modular partner API client with three honest states: Pending Bank Integration, Demo Mode, Live Integration (live only after an authenticated probe succeeds) |

---

## Monorepo layout

```
Fintech/
├── backend/
│   ├── app/
│   │   ├── api/            # auth, users, catalog, market, loans, reports, ai,
│   │   │                   # dashboard, applications, institutional, admin
│   │   ├── core/           # config, database, security
│   │   ├── models/         # 17 SQLAlchemy models
│   │   ├── schemas/        # Pydantic request/response models
│   │   ├── services/       # finance, market, geo, advisor, report, catalog, audit
│   │   ├── main.py         # app, CORS, rate limiting, security headers, startup seed
│   │   └── seed_demo.py    # demo users, institutions, catalog, schemes
│   ├── requirements.txt
│   └── .env.example
├── frontend/
│   ├── src/
│   │   ├── components/      # AppShell, Map, Logo, shared UI, shadcn ui/*
│   │   ├── contexts/        # AuthContext, I18nProvider
│   │   ├── lib/             # api client, types, i18n, formatters
│   │   └── pages/           # 19 pages (landing, auth, dashboard, admin, …)
│   ├── vite.config.ts       # /api proxy -> http://localhost:8000
│   └── .env.example
└── docs/
    └── postgis_schema.sql   # production PostgreSQL + PostGIS schema
```

---

## Quick start

### 1. Backend

```bash
cd backend
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env          # optional; defaults work out of the box
python -m app.seed_demo       # seed demo users, schemes and catalog
uvicorn app.main:app --reload --port 8000
```

- API: http://localhost:8000/api
- Swagger: http://localhost:8000/api/docs
- Health: http://localhost:8000/api/health

The app also seeds the catalog/demo data on startup if the database is empty.

### 2. Frontend

```bash
cd frontend
npm install
npm run dev        # http://localhost:5173  (proxies /api to :8000)
```

Production build / checks:

```bash
npm run typecheck
npm run build
npm run lint
```

---

## Demo accounts

Password for all: **`Demo@1234`**

| Role | Email |
|---|---|
| Entrepreneur | `entrepreneur@gramsetu.in` |
| Institutional officer | `officer@gramsetu.in` |
| Administrator | `admin@gramsetu.in` |

New registrations return a demo verification code in the response (no email gateway in this build); verify from the sign-up flow.

---

## Financial rules (single source of truth: `backend/app/services/finance.py`)

- **Split:** beneficiary contribution **10%**, institutional loan **90%**.
- **Project cost** = available margin ÷ contribution % (default 10%).
- **Micro Finance:** project ≤ ₹1,40,000 · loan ≤ ₹1,25,000 · 6.5% p.a. · 3 years · 3-month moratorium.
- **Term Loan:** project ≤ ₹50,00,000 · loan ≤ ₹45,00,000 · 8% p.a. · 7 years · 6-month moratorium.
- Loans are capped at the scheme maximum; the excess is surfaced as `additional_funding_required` plus a warning.
- Repayment is **quarterly amortisation**. Interest during the moratorium is **not waived** — it is either capitalised or added to the first instalment (configurable).
- Affordability bands are derived from projected monthly cash flow vs. monthly instalment.

---

## Key API routes

All routes are under `/api`.

- `POST /auth/register`, `POST /auth/login-json`, `POST /auth/verify`, password reset
- `GET/PATCH /users/me`, `GET /users/me/profile`
- `GET /catalog/categories`, `GET /catalog/schemes`
- `POST /market/analyse`, `GET /market/analyses`, `POST/GET /market/recommendations`
- `POST /network/coverage`, `POST /network/verify` (see `docs/network-coverage.md`)
- `POST /loans/calculate`, `POST /loans/quick`, `GET /loans/`, `POST /loans/repayment`
- `POST/GET /reports/`, `GET /reports/{id}`, `GET /reports/{id}/pdf`, `DELETE /reports/{id}`
- `POST /ai/chat`, `GET /ai/conversations`, `GET /ai/conversations/{id}`
- `GET /dashboard/entrepreneur`
- `POST/GET /applications/`, `PATCH /applications/{id}/review`
- `GET /institutional/dashboard`, `GET /institutional/reports`, `PATCH /institutional/reports/{id}/status`
- `GET /admin/dashboard`, user role/activation, schemes, categories, institutions, audit logs, data sources

JWT bearer auth is required for all non-public routes.

---

## Honest data & AI behaviour

- **Market:** OSM Nominatim geocoding + Overpass competitor query where possible; population, households and area come from the official Census of India 2011 open API for the matched block/sub-district or district. Deterministic demo fallback otherwise. Every analysis stores `data_source`, `confidence`, `is_demo` and assumptions.
- **Recommendations:** explainable scoring (demand, competition, capital fit, resources) returning reasoning, SWOT, pricing, risks and an opportunity score.
- **AI advisor:** uses Anthropic Claude when `ANTHROPIC_API_KEY` is set, an OpenAI-compatible endpoint when `LLM_API_KEY` is set, and otherwise a deterministic rule-based advisor. Claude is grounded with a curated GRAM-SETU product and rural-finance curriculum in `backend/app/services/advisor_knowledge.py`, the user's live account/market/loan/subscription context, and recent conversation history. This is prompt-grounding rather than provider-side fine-tuning, so facts can be updated safely without retraining a model. Conversations are persisted and API keys stay server-side.
- **Reports:** generated locally with fpdf2, sanitised to Latin-1-safe PDF text. Download/print from the Reports page.
- **Bank connect:** modular integration under `backend/app/integrations/` (`bank_config`, `bank_auth`, `bank_client`, `bank_service`). Three states are exposed by `GET /api/financial/connect-status`:
  - **Pending Bank Integration (red):** `BANK_INTEGRATION_ENABLED=false` or credentials/HTTPS verification incomplete. Schemes, eligibility and enquiries still work; enquiries are stored locally and never marked as submitted.
  - **Demo Mode (yellow):** `BANK_INTEGRATION_ENABLED=true` + `BANK_DEMO_MODE=true`. Sample products and simulated references only; no network calls to a bank.
  - **Live Integration (green):** enabled with credentials, and an authenticated probe of the partner API succeeds. Consented enquiries are POSTed (Bearer key + optional HMAC-SHA256), partner reference IDs are stored, and failures fall back to Pending Bank Integration. No lender approval is ever fabricated.
  Partner configuration lives only in the backend environment; nothing is exposed to the browser. Real credentials and an approved bank/NBFC/LSP/Account Aggregator agreement are still required for live mode.

---

## Production notes

1. Set a strong `SECRET_KEY`, a PostgreSQL/PostGIS `DATABASE_URL`, and locked-down `CORS_ORIGINS`.
2. Apply `docs/postgis_schema.sql` (or use Alembic) and seed reference data.
3. Configure Anthropic Claude by setting `ANTHROPIC_API_KEY` (and optionally `ANTHROPIC_MODEL`); the advisor also supports an OpenAI-compatible fallback through `LLM_API_KEY`. The Census of India 2011 population API is open access and enabled by default; set `MOSPI_CENSUS_ENABLED=false` to force demonstration population estimates. Where licensed, connect real AGMARKNET data providers.
4. For bank connectivity, obtain an approved partner API agreement, then set `BANK_INTEGRATION_ENABLED=true`, `BANK_DEMO_MODE=false`, `BANK_API_BASE_URL`, `BANK_API_KEY` and (if used) `BANK_API_SECRET` / `BANK_API_PARTNER_ID`. Set `BANK_DEMO_MODE=true` for safe demos. Live state is shown only after `GET /api/financial/connect-status` verifies the partner. Never invent figures or credentials.
5. Serve the frontend `dist/` behind TLS and put the API behind a reverse proxy with rate limiting.
6. Rotate credentials, enable database backups, and review audit logs regularly.

---

## Disclaimer

GRAM-SETU AI provides planning and advisory tools. It does not lend money, sanction loans, or guarantee business outcomes. Scheme terms and eligibility shown are configurable and must be confirmed with the implementing institution. AI recommendations may use demonstration estimates and are not official approvals.
