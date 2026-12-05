-- GRAM-SETU AI — production PostgreSQL + PostGIS schema
-- Mirrors backend/app/models/__init__.py. Apply with:
--   psql "$DATABASE_URL" -f docs/postgis_schema.sql
-- Then seed reference/demo data with: python -m app.seed_demo
--
-- Notes:
--   * IDs are VARCHAR(32) application-generated hex strings (see models.uid).
--   * JSON columns are JSONB in production.
--   * Spatial columns use geography(Point, 4326) for accurate metre distances.

CREATE EXTENSION IF NOT EXISTS postgis;

BEGIN;

-- ---------------------------------------------------------------- users
CREATE TABLE IF NOT EXISTS users (
    id                VARCHAR(32) PRIMARY KEY,
    full_name         VARCHAR(160) NOT NULL,
    email             VARCHAR(255) NOT NULL UNIQUE,
    mobile            VARCHAR(20)  NOT NULL,
    password_hash     VARCHAR(255) NOT NULL,
    role              VARCHAR(30)  NOT NULL DEFAULT 'entrepreneur',
    language          VARCHAR(8)   NOT NULL DEFAULT 'en',
    is_active         BOOLEAN      NOT NULL DEFAULT TRUE,
    is_verified       BOOLEAN      NOT NULL DEFAULT FALSE,
    verification_code VARCHAR(12),
    institution_id    VARCHAR(32),
    last_login_at     TIMESTAMPTZ,
    consent_data_use  BOOLEAN      NOT NULL DEFAULT FALSE,
    created_at        TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ  NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_users_email ON users (email);
CREATE INDEX IF NOT EXISTS ix_users_mobile ON users (mobile);
CREATE INDEX IF NOT EXISTS ix_users_role ON users (role);

CREATE TABLE IF NOT EXISTS user_profiles (
    id                 VARCHAR(32) PRIMARY KEY,
    user_id            VARCHAR(32) NOT NULL UNIQUE REFERENCES users(id) ON DELETE CASCADE,
    state              VARCHAR(80)  NOT NULL DEFAULT '',
    district           VARCHAR(80)  NOT NULL DEFAULT '',
    block              VARCHAR(80)  NOT NULL DEFAULT '',
    gram_panchayat     VARCHAR(120) NOT NULL DEFAULT '',
    village            VARCHAR(120) NOT NULL DEFAULT '',
    latitude           DOUBLE PRECISION,
    longitude          DOUBLE PRECISION,
    location_point     geography(Point, 4326),
    available_capital  DOUBLE PRECISION NOT NULL DEFAULT 0,
    business_experience VARCHAR(40) NOT NULL DEFAULT 'none',
    preferred_category VARCHAR(80),
    available_resources TEXT NOT NULL DEFAULT '',
    created_at         TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at         TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_user_profiles_user ON user_profiles (user_id);
CREATE INDEX IF NOT EXISTS ix_user_profiles_point ON user_profiles USING GIST (location_point);

-- ---------------------------------------------------------------- institutions
CREATE TABLE IF NOT EXISTS institutions (
    id            VARCHAR(32) PRIMARY KEY,
    name          VARCHAR(200) NOT NULL UNIQUE,
    type          VARCHAR(60)  NOT NULL DEFAULT 'bank',
    state         VARCHAR(80)  NOT NULL DEFAULT '',
    district      VARCHAR(80)  NOT NULL DEFAULT '',
    contact_email VARCHAR(255) NOT NULL DEFAULT '',
    is_active     BOOLEAN      NOT NULL DEFAULT TRUE,
    created_at    TIMESTAMPTZ  NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ  NOT NULL DEFAULT now()
);

ALTER TABLE users
    DROP CONSTRAINT IF EXISTS fk_users_institution;
ALTER TABLE users
    ADD CONSTRAINT fk_users_institution
    FOREIGN KEY (institution_id) REFERENCES institutions(id) ON DELETE SET NULL;

-- ---------------------------------------------------------------- catalog
CREATE TABLE IF NOT EXISTS business_categories (
    id          VARCHAR(32) PRIMARY KEY,
    slug        VARCHAR(80)  NOT NULL UNIQUE,
    name        VARCHAR(120) NOT NULL,
    name_kn     VARCHAR(160) NOT NULL DEFAULT '',
    name_hi     VARCHAR(160) NOT NULL DEFAULT '',
    icon        VARCHAR(60)  NOT NULL DEFAULT 'briefcase',
    description TEXT NOT NULL DEFAULT '',
    is_active   BOOLEAN NOT NULL DEFAULT TRUE,
    is_demo     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_business_categories_slug ON business_categories (slug);

CREATE TABLE IF NOT EXISTS business_opportunities (
    id                   VARCHAR(32) PRIMARY KEY,
    category_slug        VARCHAR(80)  NOT NULL,
    name                 VARCHAR(160) NOT NULL,
    name_kn              VARCHAR(200) NOT NULL DEFAULT '',
    name_hi              VARCHAR(200) NOT NULL DEFAULT '',
    min_investment       DOUBLE PRECISION NOT NULL DEFAULT 100000,
    max_investment       DOUBLE PRECISION NOT NULL DEFAULT 500000,
    description          TEXT NOT NULL DEFAULT '',
    base_monthly_revenue DOUBLE PRECISION NOT NULL DEFAULT 60000,
    base_margin          DOUBLE PRECISION NOT NULL DEFAULT 0.22,
    risk_level           VARCHAR(20) NOT NULL DEFAULT 'medium',
    required_resources   JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_demo              BOOLEAN NOT NULL DEFAULT TRUE,
    created_at           TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at           TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_business_opportunities_category ON business_opportunities (category_slug);

CREATE TABLE IF NOT EXISTS government_schemes (
    id                           VARCHAR(32) PRIMARY KEY,
    code                         VARCHAR(40) NOT NULL UNIQUE,
    name                         VARCHAR(200) NOT NULL,
    description                  TEXT NOT NULL DEFAULT '',
    min_project_cost             DOUBLE PRECISION NOT NULL DEFAULT 0,
    max_project_cost             DOUBLE PRECISION NOT NULL DEFAULT 0,
    max_loan_amount              DOUBLE PRECISION NOT NULL DEFAULT 0,
    interest_rate                DOUBLE PRECISION NOT NULL DEFAULT 0,
    tenure_years                 INTEGER NOT NULL DEFAULT 3,
    moratorium_months            INTEGER NOT NULL DEFAULT 3,
    beneficiary_contribution_pct DOUBLE PRECISION NOT NULL DEFAULT 0.10,
    is_active                    BOOLEAN NOT NULL DEFAULT TRUE,
    created_at                   TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                   TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_government_schemes_code ON government_schemes (code);

-- ---------------------------------------------------------------- locations & market
CREATE TABLE IF NOT EXISTS locations (
    id             VARCHAR(32) PRIMARY KEY,
    user_id        VARCHAR(32) REFERENCES users(id) ON DELETE SET NULL,
    state          VARCHAR(80)  NOT NULL,
    district       VARCHAR(80)  NOT NULL,
    block          VARCHAR(80)  NOT NULL DEFAULT '',
    gram_panchayat VARCHAR(120) NOT NULL DEFAULT '',
    village        VARCHAR(120) NOT NULL DEFAULT '',
    latitude       DOUBLE PRECISION,
    longitude      DOUBLE PRECISION,
    location_point geography(Point, 4326),
    radius_km      DOUBLE PRECISION NOT NULL DEFAULT 8.0,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at     TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_locations_point ON locations USING GIST (location_point);

CREATE TABLE IF NOT EXISTS market_analysis (
    id                     VARCHAR(32) PRIMARY KEY,
    user_id                VARCHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    location_id            VARCHAR(32) REFERENCES locations(id) ON DELETE SET NULL,
    radius_km              DOUBLE PRECISION NOT NULL DEFAULT 8.0,
    population             INTEGER NOT NULL DEFAULT 0,
    households             INTEGER NOT NULL DEFAULT 0,
    potential_customers    INTEGER NOT NULL DEFAULT 0,
    purchasing_power_index DOUBLE PRECISION NOT NULL DEFAULT 0,
    demand_index           DOUBLE PRECISION NOT NULL DEFAULT 0,
    accessibility_score    DOUBLE PRECISION NOT NULL DEFAULT 0,
    competitor_count       INTEGER NOT NULL DEFAULT 0,
    payload                JSONB NOT NULL DEFAULT '{}'::jsonb,
    data_source            VARCHAR(200) NOT NULL DEFAULT 'demonstration',
    confidence             VARCHAR(20)  NOT NULL DEFAULT 'low',
    is_demo                BOOLEAN NOT NULL DEFAULT TRUE,
    created_at             TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at             TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_market_analysis_user ON market_analysis (user_id);
CREATE INDEX IF NOT EXISTS ix_market_user_created ON market_analysis (user_id, created_at);

CREATE TABLE IF NOT EXISTS competitor_locations (
    id          VARCHAR(32) PRIMARY KEY,
    analysis_id VARCHAR(32) REFERENCES market_analysis(id) ON DELETE CASCADE,
    name        VARCHAR(200) NOT NULL DEFAULT 'Unnamed business',
    category    VARCHAR(80)  NOT NULL DEFAULT 'other',
    latitude    DOUBLE PRECISION NOT NULL,
    longitude   DOUBLE PRECISION NOT NULL,
    location_point geography(Point, 4326),
    distance_km DOUBLE PRECISION NOT NULL DEFAULT 0,
    source      VARCHAR(120) NOT NULL DEFAULT 'OpenStreetMap',
    is_demo     BOOLEAN NOT NULL DEFAULT TRUE,
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_competitor_analysis ON competitor_locations (analysis_id);
CREATE INDEX IF NOT EXISTS ix_competitor_category ON competitor_locations (category);
CREATE INDEX IF NOT EXISTS ix_competitor_point ON competitor_locations USING GIST (location_point);

CREATE TABLE IF NOT EXISTS business_recommendations (
    id                  VARCHAR(32) PRIMARY KEY,
    user_id             VARCHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    analysis_id         VARCHAR(32) REFERENCES market_analysis(id) ON DELETE SET NULL,
    category_slug       VARCHAR(80)  NOT NULL,
    business_name       VARCHAR(160) NOT NULL,
    opportunity_score   DOUBLE PRECISION NOT NULL DEFAULT 0,
    estimated_investment DOUBLE PRECISION NOT NULL DEFAULT 0,
    demand_level        VARCHAR(20) NOT NULL DEFAULT 'medium',
    competition_level   VARCHAR(20) NOT NULL DEFAULT 'medium',
    potential_customers INTEGER NOT NULL DEFAULT 0,
    monthly_expenses    DOUBLE PRECISION NOT NULL DEFAULT 0,
    monthly_revenue     DOUBLE PRECISION NOT NULL DEFAULT 0,
    monthly_profit      DOUBLE PRECISION NOT NULL DEFAULT 0,
    break_even_months   DOUBLE PRECISION NOT NULL DEFAULT 0,
    risks               JSONB NOT NULL DEFAULT '[]'::jsonb,
    resources           JSONB NOT NULL DEFAULT '[]'::jsonb,
    reasoning           TEXT NOT NULL DEFAULT '',
    payload             JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_demo             BOOLEAN NOT NULL DEFAULT TRUE,
    created_at          TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at          TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_business_recommendations_user ON business_recommendations (user_id);
CREATE INDEX IF NOT EXISTS ix_business_recommendations_category ON business_recommendations (category_slug);
CREATE INDEX IF NOT EXISTS ix_reco_user_created ON business_recommendations (user_id, created_at);

-- ---------------------------------------------------------------- finance
CREATE TABLE IF NOT EXISTS loan_calculations (
    id                          VARCHAR(32) PRIMARY KEY,
    user_id                     VARCHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    scheme_code                 VARCHAR(40) NOT NULL DEFAULT '',
    available_margin            DOUBLE PRECISION NOT NULL,
    project_cost                DOUBLE PRECISION NOT NULL,
    loan_required               DOUBLE PRECISION NOT NULL,
    eligible_loan               DOUBLE PRECISION NOT NULL,
    beneficiary_contribution    DOUBLE PRECISION NOT NULL,
    additional_funding_required DOUBLE PRECISION NOT NULL DEFAULT 0,
    interest_rate               DOUBLE PRECISION NOT NULL DEFAULT 0,
    tenure_years                INTEGER NOT NULL DEFAULT 0,
    moratorium_months           INTEGER NOT NULL DEFAULT 0,
    quarterly_instalment        DOUBLE PRECISION NOT NULL DEFAULT 0,
    total_interest              DOUBLE PRECISION NOT NULL DEFAULT 0,
    total_repayment             DOUBLE PRECISION NOT NULL DEFAULT 0,
    is_within_scheme            BOOLEAN NOT NULL DEFAULT TRUE,
    warnings                    JSONB NOT NULL DEFAULT '[]'::jsonb,
    payload                     JSONB NOT NULL DEFAULT '{}'::jsonb,
    created_at                  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at                  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_loan_calculations_user ON loan_calculations (user_id);

CREATE TABLE IF NOT EXISTS repayment_schedules (
    id            VARCHAR(32) PRIMARY KEY,
    loan_id       VARCHAR(32) NOT NULL REFERENCES loan_calculations(id) ON DELETE CASCADE,
    schedule      JSONB NOT NULL DEFAULT '[]'::jsonb,
    affordability JSONB NOT NULL DEFAULT '{}'::jsonb,
    start_date    VARCHAR(20) NOT NULL DEFAULT '',
    created_at    TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at    TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_repayment_schedules_loan ON repayment_schedules (loan_id);

CREATE TABLE IF NOT EXISTS operational_expenses (
    id              VARCHAR(32) PRIMARY KEY,
    user_id         VARCHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    label           VARCHAR(120) NOT NULL,
    raw_material    DOUBLE PRECISION NOT NULL DEFAULT 0,
    labour          DOUBLE PRECISION NOT NULL DEFAULT 0,
    transportation  DOUBLE PRECISION NOT NULL DEFAULT 0,
    electricity     DOUBLE PRECISION NOT NULL DEFAULT 0,
    maintenance     DOUBLE PRECISION NOT NULL DEFAULT 0,
    working_capital DOUBLE PRECISION NOT NULL DEFAULT 0,
    monthly_revenue DOUBLE PRECISION NOT NULL DEFAULT 0,
    created_at      TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at      TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_operational_expenses_user ON operational_expenses (user_id);

-- ---------------------------------------------------------------- reports, AI, applications, audit
CREATE TABLE IF NOT EXISTS feasibility_reports (
    id                VARCHAR(32) PRIMARY KEY,
    user_id           VARCHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    title             VARCHAR(200) NOT NULL,
    business_name     VARCHAR(160) NOT NULL DEFAULT '',
    location_label    VARCHAR(255) NOT NULL DEFAULT '',
    recommendation_id VARCHAR(32),
    loan_id           VARCHAR(32),
    status            VARCHAR(30) NOT NULL DEFAULT 'draft',
    summary           JSONB NOT NULL DEFAULT '{}'::jsonb,
    payload           JSONB NOT NULL DEFAULT '{}'::jsonb,
    data_sources      JSONB NOT NULL DEFAULT '[]'::jsonb,
    is_demo           BOOLEAN NOT NULL DEFAULT TRUE,
    created_at        TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at        TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_feasibility_reports_user ON feasibility_reports (user_id);
CREATE INDEX IF NOT EXISTS ix_feasibility_reports_status ON feasibility_reports (status);

CREATE TABLE IF NOT EXISTS ai_conversations (
    id          VARCHAR(32) PRIMARY KEY,
    user_id     VARCHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    session_key VARCHAR(64) NOT NULL,
    title       VARCHAR(200) NOT NULL DEFAULT 'New conversation',
    language    VARCHAR(8)  NOT NULL DEFAULT 'en',
    messages    JSONB NOT NULL DEFAULT '[]'::jsonb,
    engine      VARCHAR(40) NOT NULL DEFAULT 'rule-based',
    created_at  TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at  TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_ai_conversations_user ON ai_conversations (user_id);
CREATE INDEX IF NOT EXISTS ix_ai_conversations_session ON ai_conversations (session_key);

CREATE TABLE IF NOT EXISTS applications (
    id               VARCHAR(32) PRIMARY KEY,
    user_id          VARCHAR(32) NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    institution_id   VARCHAR(32) REFERENCES institutions(id) ON DELETE SET NULL,
    report_id        VARCHAR(32),
    scheme_code      VARCHAR(40) NOT NULL DEFAULT '',
    requested_amount DOUBLE PRECISION NOT NULL DEFAULT 0,
    status           VARCHAR(30) NOT NULL DEFAULT 'submitted',
    officer_comments TEXT NOT NULL DEFAULT '',
    reviewed_by      VARCHAR(32),
    created_at       TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at       TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_applications_user ON applications (user_id);
CREATE INDEX IF NOT EXISTS ix_applications_institution ON applications (institution_id);
CREATE INDEX IF NOT EXISTS ix_applications_status ON applications (status);

CREATE TABLE IF NOT EXISTS audit_logs (
    id         VARCHAR(32) PRIMARY KEY,
    actor_id   VARCHAR(32),
    actor_role VARCHAR(30) NOT NULL DEFAULT '',
    action     VARCHAR(80) NOT NULL,
    entity     VARCHAR(80) NOT NULL DEFAULT '',
    entity_id  VARCHAR(32),
    detail     JSONB NOT NULL DEFAULT '{}'::jsonb,
    ip_address VARCHAR(60),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now()
);
CREATE INDEX IF NOT EXISTS ix_audit_logs_actor ON audit_logs (actor_id);
CREATE INDEX IF NOT EXISTS ix_audit_logs_action ON audit_logs (action);

COMMIT;

-- ---------------------------------------------------------------- optional triggers
-- Keep geographic points in sync with lat/long columns.
CREATE OR REPLACE FUNCTION sync_location_point() RETURNS trigger AS $$
BEGIN
    IF NEW.latitude IS NOT NULL AND NEW.longitude IS NOT NULL THEN
        NEW.location_point := ST_SetSRID(ST_MakePoint(NEW.longitude, NEW.latitude), 4326)::geography;
    ELSE
        NEW.location_point := NULL;
    END IF;
    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

DROP TRIGGER IF EXISTS trg_user_profiles_point ON user_profiles;
CREATE TRIGGER trg_user_profiles_point BEFORE INSERT OR UPDATE ON user_profiles
    FOR EACH ROW EXECUTE FUNCTION sync_location_point();

DROP TRIGGER IF EXISTS trg_locations_point ON locations;
CREATE TRIGGER trg_locations_point BEFORE INSERT OR UPDATE ON locations
    FOR EACH ROW EXECUTE FUNCTION sync_location_point();

DROP TRIGGER IF EXISTS trg_competitor_point ON competitor_locations;
CREATE TRIGGER trg_competitor_point BEFORE INSERT OR UPDATE ON competitor_locations
    FOR EACH ROW EXECUTE FUNCTION sync_location_point();
