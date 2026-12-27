"""Application configuration loaded from environment variables."""

from functools import lru_cache
import os
from pathlib import Path
from pydantic import AliasChoices, Field
from pydantic_settings import BaseSettings, SettingsConfigDict

BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(str(BACKEND_DIR / ".env"), str(PROJECT_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "Twiggy Genie"
    environment: str = "development"
    debug: bool = True

    # Database
    database_url: str = f"sqlite:///{(BACKEND_DIR / 'twiggy_genie.db').as_posix()}"

    # JWT auth (for production, always override JWT_SECRET_KEY in env)
    jwt_secret_key: str = "dev-only-twiggy-genie-change-me-in-production-32chars"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7  # 7 days

    # Gemini AI (accept GEMINI_API_KEY or GOOGLE_API_KEY)
    gemini_api_key: str | None = Field(
        default=None,
        validation_alias=AliasChoices("GEMINI_API_KEY", "GOOGLE_API_KEY"),
    )
    gemini_model: str = "gemini-3.5-flash-lite"

    # MCP server URL that the Genie agent connects to (defaults dynamically to PORT when set)
    mcp_server_url: str | None = None

    # Delivery ETA & pricing
    avg_city_speed_kmph: float = 22.0
    base_handling_minutes: int = 4
    default_travel_distance_km: float = 3.5
    delivery_fee_base: float = 25.0
    delivery_fee_per_km: float = 7.0
    free_delivery_threshold: float = 499.0
    tax_rate: float = 0.05
    packaging_fee: float = 15.0
    high_value_order_threshold: float = 2000.0
    confirmation_ttl_minutes: int = 10

    # Simulator
    simulator_enabled: bool = True
    simulator_step_seconds: int = 12

    # Dataset
    dataset_dir: str = str(PROJECT_ROOT / "data" / "twiggy_genie_v1")

    # CORS
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    @property
    def resolved_dataset_dir(self) -> Path:
        p = Path(self.dataset_dir)
        if not p.is_absolute():
            p = (BACKEND_DIR / p).resolve()
        return p

    @property
    def has_gemini_key(self) -> bool:
        return bool(
            self.gemini_api_key
            and self.gemini_api_key.strip()
            and self.gemini_api_key.strip() != "your-gemini-api-key-here"
        )


@lru_cache
def get_settings() -> Settings:
    s = Settings()
    # Normalize Postgres scheme for SQLAlchemy + psycopg v3 while preserving all query parameters (e.g., Neon SSL params)
    if s.database_url.startswith("postgres://"):
        s.database_url = "postgresql+psycopg://" + s.database_url[len("postgres://"):]
    elif s.database_url.startswith("postgresql://"):
        s.database_url = "postgresql+psycopg://" + s.database_url[len("postgresql://"):]
    # Derive loopback MCP_SERVER_URL from assigned PORT (e.g. Render) when not explicitly set
    if not s.mcp_server_url or not s.mcp_server_url.strip():
        port = os.environ.get("PORT", "8000").strip() or "8000"
        s.mcp_server_url = f"http://127.0.0.1:{port}/mcp"
    # Resolve relative SQLite paths against BACKEND_DIR so running scripts from
    # project root vs backend/ always uses the exact same database file.
    if s.database_url.startswith("sqlite:///./"):
        rel = s.database_url[len("sqlite:///./"):]
        s.database_url = f"sqlite:///{(BACKEND_DIR / rel).resolve().as_posix()}"
    if s.environment.lower() == "production" and "dev-only" in s.jwt_secret_key:
        import logging
        logging.getLogger(__name__).warning(
            "SECURITY WARNING: JWT_SECRET_KEY is using the default dev value in production!"
        )
    return s


# Default city coordinates (centroid of dataset restaurants) used when a user
# has not set custom GPS coordinates on their delivery address.
CITY_CENTERS: dict[str, tuple[float, float]] = {
    "Bengaluru": (12.96801, 77.58710),
    "Chennai": (13.06893, 80.27467),
    "Delhi": (28.62248, 77.21457),
    "Hyderabad": (17.38923, 78.48036),
    "Mumbai": (19.05897, 72.87822),
    "Pune": (18.51159, 73.87447),
}

CITY_DEFAULT_ADDRESSES: dict[str, str] = {
    "Bengaluru": "12 MG Road, Indiranagar, Bengaluru 560038",
    "Chennai": "45 Anna Salai, T. Nagar, Chennai 600017",
    "Delhi": "18 Connaught Place, New Delhi 110001",
    "Hyderabad": "24 Road No. 12, Banjara Hills, Hyderabad 500034",
    "Mumbai": "101 Linking Road, Bandra West, Mumbai 400050",
    "Pune": "9 FC Road, Shivajinagar, Pune 411004",
}
