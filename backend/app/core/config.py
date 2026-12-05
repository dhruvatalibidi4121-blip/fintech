from functools import lru_cache
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    APP_NAME: str = "GRAM-SETU AI"
    ENV: str = "development"
    SECRET_KEY: str = "dev-change-me-in-production-please-use-a-long-random-string"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 24
    ALGORITHM: str = "HS256"

    # Default to SQLite for zero-config local runs. Set DATABASE_URL to a
    # PostgreSQL/PostGIS DSN in production.
    DATABASE_URL: str = "sqlite:///./gramsetu.db"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173"

    # LLM integration (server-side only). Falls back to a deterministic
    # rule-based advisor when no key is configured.
    LLM_API_KEY: str = ""
    LLM_BASE_URL: str = "https://api.openai.com/v1"
    LLM_MODEL: str = "gpt-4o-mini"

    # Data provider endpoints (optional). When unset, the app runs in
    # clearly-labelled demonstration mode.
    OSM_NOMINATIM_URL: str = "https://nominatim.openstreetmap.org"
    OSM_OVERPASS_URL: str = "https://overpass-api.de/api/interpreter"
    AGMARKNET_URL: str = ""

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

    RATE_LIMIT_PER_MINUTE: int = 120

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]

    @property
    def llm_enabled(self) -> bool:
        return bool(self.LLM_API_KEY)

    @property
    def mospi_census_enabled(self) -> bool:
        return bool(self.MOSPI_CENSUS_ENABLED and self.MOSPI_CENSUS_API_URL)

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
