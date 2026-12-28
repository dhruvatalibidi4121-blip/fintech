import os
from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


def _default_database_url() -> str:
    # Vercel Functions mount the deployment bundle read-only; /tmp is writable.
    if os.environ.get("VERCEL"):
        return "sqlite:////tmp/gramsetu.db"
    return "sqlite:///./gramsetu.db"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "GRAM-SETU AI"
    ENV: str = "development"
    SECRET_KEY: str = "dev-change-me-in-production-please-use-a-long-random-string"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    ALGORITHM: str = "HS256"

    # Default to SQLite for zero-config local runs. Set DATABASE_URL to a
    # PostgreSQL/PostGIS DSN in production.
    DATABASE_URL: str = _default_database_url()
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    # AI advisor (server-side only). Priority: Anthropic > Ollama/local
    # OpenAI-compatible > hosted OpenAI-compatible > rule-based fallback.
    # Ollama needs no API key (run: ollama serve; ollama pull llama3.1).
    ANTHROPIC_API_KEY: str = ""
    ANTHROPIC_BASE_URL: str = "https://api.anthropic.com"
    ANTHROPIC_MODEL: str = "claude-sonnet-4-5"
    ANTHROPIC_VERSION: str = "2023-06-01"
    ANTHROPIC_MAX_TOKENS: int = 1000
    ANTHROPIC_TIMEOUT_SECONDS: float = 45.0

    # OpenAI-compatible endpoint (works with Ollama, LM Studio, vLLM, OpenAI).
    # For Ollama set LLM_BASE_URL=http://localhost:11434/v1 and LLM_MODEL.
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"
    OLLAMA_ENABLED: bool = False
    OLLAMA_BASE_URL: str = "http://localhost:11434/v1"
    OLLAMA_MODEL: str = "gramsetu"

    # Data provider endpoints (optional). When unset, the app runs in
    # clearly-labelled demonstration mode.
    OSM_NOMINATIM_URL: str = "https://nominatim.openstreetmap.org"
    OSM_OVERPASS_URL: str = "https://overpass-api.de/api/interpreter"
    OSM_OVERPASS_BACKUP_URL: str = "https://overpass.private.coffee/api/interpreter"
    AGMARKNET_URL: str = ""

    # Network Coverage page (optional). Without them it uses OpenStreetMap or
    # clearly-labelled demonstration data.
    OPENCELLID_API_KEY: str = ""
    OPENCELLID_URL: str = "https://opencellid.org"
    CLOUDFLARE_API_TOKEN: str = ""
    CLOUDFLARE_API_URL: str = "https://api.cloudflare.com/client/v4"
    # TRAI MySpeed results, published on data.gov.in (free key).
    DATA_GOV_API_KEY: str = ""
    DATA_GOV_API_URL: str = "https://api.data.gov.in/resource"

    # Census of India / MoSPI population data (open access, no key). Set
    # MOSPI_CENSUS_ENABLED=false to force demonstration estimates.
    MOSPI_CENSUS_ENABLED: bool = True
    MOSPI_CENSUS_API_URL: str = "https://censusindia.gov.in/nada/index.php/api"
    MOSPI_TIMEOUT_SECONDS: float = 8.0

    # Real-time bank / lending-partner API (optional). Integration is OFF by
    # default so the dashboard honestly shows "Pending Bank Integration".
    #  - BANK_INTEGRATION_ENABLED=true + BANK_DEMO_MODE=true  -> demo mode
    #  - BANK_INTEGRATION_ENABLED=true + credentials + verified -> live mode
    # Never commit real credentials. See backend/.env.example.
    BANK_INTEGRATION_ENABLED: bool = False
    BANK_DEMO_MODE: bool = False
    BANK_API_BASE_URL: str = ""
    BANK_API_KEY: str = ""
    BANK_API_SECRET: str = ""
    BANK_API_PARTNER_ID: str = ""
    BANK_API_ENQUIRY_PATH: str = "/loan-enquiries"
    BANK_API_PRODUCTS_PATH: str = "/loan-products"
    BANK_API_ELIGIBILITY_PATH: str = "/eligibility"
    BANK_API_VERIFY_PATH: str = ""
    BANK_API_AUTH_HEADER: str = "Authorization"
    BANK_API_AUTH_SCHEME: str = "Bearer"
    BANK_API_SIGNATURE_HEADER: str = "X-Signature"
    BANK_API_TIMEOUT_SECONDS: float = 15.0
    BANK_API_MAX_RETRIES: int = 2
    BANK_VERIFY_TTL_SECONDS: int = 300

    # Google Earth Engine (server-side only). Authenticate with a service
    # account key file/JSON, Application Default Credentials, or the stored
    # credentials created by `earthengine authenticate`. Never expose these
    # values to the frontend. See backend/.env.example.
    GEE_ENABLED: bool = False
    GEE_PROJECT: str = ""
    GEE_SERVICE_ACCOUNT_EMAIL: str = ""
    GEE_SERVICE_ACCOUNT_KEY_FILE: str = ""
    GEE_SERVICE_ACCOUNT_KEY_JSON: str = ""
    GEE_POPULATION_CACHE_SECONDS: int = 6 * 60 * 60
    GEE_MAX_PIXELS: int = 1_000_000_000

    # Mobile search & local demand intelligence. Google Trends is an
    # unofficial, rate-limited source of *relative* interest (0-100), never
    # absolute search volume. Google Places is optional and billing applies.
    GOOGLE_TRENDS_ENABLED: bool = True
    GOOGLE_TRENDS_TIMEOUT_SECONDS: float = 20.0
    GOOGLE_TRENDS_CACHE_SECONDS: int = 6 * 60 * 60
    GOOGLE_PLACES_ENABLED: bool = True
    GOOGLE_PLACES_API_KEY: str = ""
    GOOGLE_PLACES_TIMEOUT_SECONDS: float = 15.0
    DEMAND_MIN_GROUP_SIZE: int = 5
    DEMAND_TREND_MONTHS: int = 12
    DEMAND_MAX_COMPETITORS: int = 300

    # Razorpay payments (server-side only). Real checkout is disabled until a
    # test/live key pair and webhook secret are configured. Never simulate a
    # successful payment when credentials are missing.
    RAZORPAY_KEY_ID: str = ""
    RAZORPAY_KEY_SECRET: str = ""
    RAZORPAY_WEBHOOK_SECRET: str = ""
    RAZORPAY_API_BASE_URL: str = "https://api.razorpay.com/v1"
    RAZORPAY_CURRENCY: str = "INR"
    RAZORPAY_TIMEOUT_SECONDS: float = 20.0

    RATE_LIMIT_PER_MINUTE: int = 120

    @property
    def cors_origins(self) -> list[str]:
        origins = [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]
        for env_key in ("VERCEL_URL", "VERCEL_BRANCH_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = os.environ.get(env_key, "").strip()
            if host:
                origin = host if host.startswith("http") else f"https://{host}"
                if origin not in origins:
                    origins.append(origin)
        return origins

    @property
    def anthropic_enabled(self) -> bool:
        return bool(self.ANTHROPIC_API_KEY)

    @property
    def ollama_enabled_resolved(self) -> bool:
        # Enabled explicitly, or implicitly when base URL points to localhost ollama.
        return bool(self.OLLAMA_ENABLED) or "11434" in (self.LLM_BASE_URL or "")

    @property
    def ai_provider(self) -> str:
        if self.anthropic_enabled:
            return "anthropic"
        if self.ollama_enabled_resolved and not self.LLM_API_KEY:
            return "ollama"
        if self.LLM_API_KEY:
            return "ollama" if self.ollama_enabled_resolved else "openai"
        if self.OLLAMA_ENABLED:
            return "ollama"
        return "rule-based"

    @property
    def llm_enabled(self) -> bool:
        return self.ai_provider != "rule-based"

    @property
    def ai_base_url(self) -> str:
        if self.anthropic_enabled:
            return self.ANTHROPIC_BASE_URL
        if self.ai_provider == "ollama":
            return self.OLLAMA_BASE_URL
        return self.LLM_BASE_URL

    @property
    def ai_model(self) -> str:
        if self.anthropic_enabled:
            return self.ANTHROPIC_MODEL
        if self.ai_provider == "ollama":
            # Prefer explicit LLM_MODEL when user pointed LLM_BASE_URL at Ollama.
            if self.LLM_MODEL and self.LLM_MODEL != "gpt-4o-mini":
                return self.LLM_MODEL
            return self.OLLAMA_MODEL
        return self.LLM_MODEL

    @property
    def mospi_census_enabled(self) -> bool:
        return bool(self.MOSPI_CENSUS_ENABLED and self.MOSPI_CENSUS_API_URL)

    @property
    def google_places_configured(self) -> bool:
        return bool(self.GOOGLE_PLACES_ENABLED and self.GOOGLE_PLACES_API_KEY)

    @property
    def razorpay_configured(self) -> bool:
        return bool(self.RAZORPAY_KEY_ID and self.RAZORPAY_KEY_SECRET)

    @property
    def razorpay_mode(self) -> str:
        if not self.razorpay_configured:
            return "pending"
        return "test" if self.RAZORPAY_KEY_ID.startswith("rzp_test_") else "live"

    @property
    def bank_api_configured(self) -> bool:
        """True when integration is enabled and the minimum credentials exist."""
        return bool(
            self.BANK_INTEGRATION_ENABLED
            and self.BANK_API_BASE_URL
            and self.BANK_API_KEY
        )

    def bank_config_warnings(self) -> list[str]:
        """Configuration problems safe to log (never includes secret values)."""
        problems: list[str] = []
        if not self.BANK_INTEGRATION_ENABLED:
            return problems
        if self.BANK_DEMO_MODE:
            problems.append(
                "BANK_DEMO_MODE=true — mock bank responses are used; no real bank is contacted."
            )
            return problems
        if not self.BANK_API_BASE_URL:
            problems.append("BANK_API_BASE_URL is missing.")
        if not self.BANK_API_KEY:
            problems.append("BANK_API_KEY is missing.")
        if not self.BANK_API_PARTNER_ID:
            problems.append("BANK_API_PARTNER_ID is not set (optional but recommended).")
        if self.BANK_API_BASE_URL:
            scheme = self.BANK_API_BASE_URL.split("://", 1)[0].lower()
            local = any(h in self.BANK_API_BASE_URL for h in ("localhost", "127.0.0.1"))
            if scheme != "https" and self.ENV != "development" and not local:
                problems.append(
                    "BANK_API_BASE_URL must use HTTPS outside development."
                )
        return problems


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
