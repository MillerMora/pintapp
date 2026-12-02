"""Creación del motor de base de datos, independiente del fabricante.

SQLAlchemy genera el SQL propio de cada motor, así que el mismo código sirve para todos.
Lo único que cambia es la URL, que se arma desde ``PINTAPP_DB_ENGINE`` y las credenciales
(o se toma completa de ``PINTAPP_DB_URL``).

Se usa el modo síncrono (cada consulta corre en un hilo aparte): es el único que funciona
con TODOS los motores, incluido IBM Db2, que no tiene driver asíncrono.
"""

import logging
from typing import Any

from sqlalchemy import Engine, create_engine
from sqlalchemy.engine import URL, make_url

from backend.config import DbEngine, Settings

logger = logging.getLogger(__name__)

# motor -> (nombre del dialecto+driver en SQLAlchemy, puerto estándar)
_DIALECTS: dict[DbEngine, tuple[str, int | None]] = {
    "mariadb": ("mariadb+pymysql", 3306),
    "mysql": ("mysql+pymysql", 3306),
    "postgresql": ("postgresql+psycopg", 5432),
    "oracle": ("oracle+oracledb", 1521),
    "mssql": ("mssql+pymssql", 1433),
    "db2": ("db2+ibm_db", 50000),
    "sqlite": ("sqlite", None),
}

# Cómo pide cada driver el tiempo máximo de conexión.
_CONNECT_TIMEOUT_ARG = {
    "pymysql": "connect_timeout",
    "psycopg": "connect_timeout",
    "oracledb": "tcp_connect_timeout",
    "pymssql": "login_timeout",
}


def build_url(settings: Settings) -> URL:
    if settings.db_url is not None:
        return make_url(settings.db_url.get_secret_value())

    drivername, default_port = _DIALECTS[settings.db_engine]
    if settings.db_engine == "sqlite":
        return URL.create(drivername, database=settings.db_name)

    query: dict[str, str] = {}
    database: str | None = settings.db_name
    if settings.db_engine in ("mariadb", "mysql"):
        query["charset"] = "utf8mb4"
    elif settings.db_engine == "oracle":
        query["service_name"] = settings.db_name
        database = None

    return URL.create(
        drivername,
        username=settings.db_user,
        password=settings.db_password.get_secret_value() if settings.db_password else None,
        host=settings.db_host,
        port=settings.db_port or default_port,
        database=database,
        query=query,
    )


def create_db_engine(settings: Settings) -> Engine:
    url = build_url(settings)
    kwargs: dict[str, Any] = {"pool_pre_ping": True}
    connect_args: dict[str, Any] = {}

    if url.get_backend_name() == "sqlite":
        connect_args["check_same_thread"] = False  # las consultas corren en varios hilos
    else:
        kwargs.update(
            pool_size=settings.db_pool_size,
            max_overflow=0,
            pool_timeout=settings.db_pool_timeout_seconds,
            pool_recycle=1800,  # evita conexiones que el servidor ya cerró por inactividad
        )
        timeout_arg = _CONNECT_TIMEOUT_ARG.get(url.get_driver_name())
        if timeout_arg:
            connect_args[timeout_arg] = settings.db_connect_timeout_seconds

    try:
        engine = create_engine(url, connect_args=connect_args, **kwargs)
    except Exception as exc:  # dialecto desconocido o driver sin instalar
        # No se incluye la URL en el mensaje para no filtrar la contraseña a los logs.
        raise RuntimeError(
            f"No se pudo preparar la conexión a la base de datos ({url.drivername}). "
            "Revisa PINTAPP_DB_ENGINE / PINTAPP_DB_URL y que el driver esté instalado "
            "(ver requirements.txt)."
        ) from exc
    logger.info("Base de datos configurada: %s", url.drivername)
    return engine
