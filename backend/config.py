"""Configuración del backend.

Los valores se leen de variables de entorno con prefijo ``PINTAPP_`` o del archivo
``backend/.env`` (ver ``.env.example``). Los secretos (contraseña de la BD, clave de la
IA) son ``SecretStr``: nunca aparecen en logs ni en ``repr``.
"""

from pathlib import Path
from typing import Literal, Self

from pydantic import Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent

# Texto provisional: debe ser reemplazado por el texto legal definitivo de la tienda.
DEFAULT_TERMS_TEXT = (
    "Al continuar aceptas que PintApp use tu fotografía únicamente para generar "
    "una vista previa de las prendas que elijas. Tu foto se envía a un servicio de "
    "inteligencia artificial de terceros solo para crear esa imagen, no se guarda de "
    "forma permanente y se elimina de PintApp cuando termina tu sesión. Si no aceptas, "
    "la sesión se cierra sin guardar nada."
)

DbEngine = Literal["mariadb", "mysql", "postgresql", "sqlite", "oracle", "mssql", "db2"]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="PINTAPP_",
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # --- Servidor ---
    environment: Literal["development", "production"] = "development"
    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    reload: bool = False
    log_level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    cors_origins: list[str] = Field(default_factory=list)

    # --- Base de datos (cambiar de motor = cambiar DB_ENGINE y las credenciales) ---
    db_engine: DbEngine = "mariadb"
    db_host: str = "127.0.0.1"
    db_port: int | None = Field(default=None, ge=1, le=65535)  # None = puerto estándar del motor
    db_name: str = "pintapp"  # en SQLite: ruta del archivo; en Oracle: service name
    db_user: str | None = None
    db_password: SecretStr | None = None
    # URL completa de SQLAlchemy: si se define, reemplaza a todas las variables DB_* anteriores.
    db_url: SecretStr | None = None
    db_pool_size: int = Field(default=5, ge=1, le=50)
    db_pool_timeout_seconds: float = Field(default=10.0, gt=0)
    db_connect_timeout_seconds: int = Field(default=5, ge=1)

    # --- Catálogo ---
    category_zones_path: Path = BASE_DIR / "data" / "category_zones.json"
    thumbnail_max_side_px: int = Field(default=512, ge=64, le=2048)
    thumbnail_cache_max_entries: int = Field(default=256, ge=0)
    thumbnail_cache_ttl_seconds: int = Field(default=600, ge=1)

    # --- Sesión del cliente (kiosco) ---
    session_idle_ttl_seconds: int = Field(default=600, ge=1)
    session_max_lifetime_seconds: int = Field(default=1800, ge=1)
    session_max_active: int = Field(default=50, ge=1)
    session_cleanup_interval_seconds: float = Field(default=30.0, gt=0)
    terms_version: str = "1.1"
    terms_text: str = DEFAULT_TERMS_TEXT

    # --- Foto del cliente ---
    photo_max_bytes: int = Field(default=8 * 1024 * 1024, ge=1024)
    photo_max_pixels: int = Field(default=40_000_000, ge=10_000)
    photo_min_side_px: int = Field(default=480, ge=1)
    photo_max_side_px: int = Field(default=1536, ge=64)
    photo_jpeg_quality: int = Field(default=88, ge=40, le=100)

    # --- Generación de imágenes ---
    generator_provider: Literal["gemini", "simulated"] = "gemini"
    generation_workers: int = Field(default=1, ge=1, le=16)
    generation_queue_max: int = Field(default=20, ge=1)
    generation_timeout_seconds: float = Field(default=120.0, gt=0)
    generation_max_retries: int = Field(default=3, ge=0, le=10)
    # Máximo de prendas por generación. Gemini admite hasta 10 imágenes de objetos
    # además de la persona, pero con menos referencias la fidelidad es mejor.
    generation_max_items: int = Field(default=8, ge=1, le=10)
    # Lado máximo de las imágenes que se envían a la IA (menos píxeles = menos tokens y costo).
    ai_input_max_side_px: int = Field(default=1024, ge=256, le=4096)

    # --- Gemini ---
    gemini_api_key: SecretStr | None = None
    gemini_model: str = "gemini-nano-banana-2.1"
    gemini_image_size: Literal["1K", "2K", "4K"] = "1K"
    gemini_thinking_level: Literal["minimal", "medium", "high"] | None = "minimal"
    gemini_http_attempts: int = Field(default=2, ge=1, le=5)  # intentos HTTP por generación
    gemini_request_timeout_seconds: float = Field(default=100.0, gt=0)
    gemini_base_url: str | None = None  # solo para proxies o pruebas

    # --- Generador simulado (desarrollo sin gastar en la IA) ---
    sim_min_seconds: float = Field(default=3.0, ge=0)
    sim_max_seconds: float = Field(default=6.0, ge=0)
    sim_failure_rate: float = Field(default=0.0, ge=0, le=1)

    @model_validator(mode="after")
    def _check_consistency(self) -> Self:
        if self.sim_max_seconds < self.sim_min_seconds:
            raise ValueError("sim_max_seconds no puede ser menor que sim_min_seconds")
        if self.photo_min_side_px > self.photo_max_side_px:
            raise ValueError("photo_min_side_px no puede superar photo_max_side_px")
        if self.session_max_lifetime_seconds < self.session_idle_ttl_seconds:
            raise ValueError(
                "session_max_lifetime_seconds no puede ser menor que session_idle_ttl_seconds"
            )
        if self.gemini_request_timeout_seconds >= self.generation_timeout_seconds:
            raise ValueError(
                "gemini_request_timeout_seconds debe ser menor que generation_timeout_seconds"
            )
        return self

    @property
    def docs_enabled(self) -> bool:
        return self.environment == "development"
