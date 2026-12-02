"""Ensamblado de la aplicación: aquí se decide qué implementación usa cada puerto.

Para usar otra IA, se agrega una rama en ``_build_generator`` (ver README). Para otra fuente
de inventario distinta de la BD SQL, se reemplaza ``SqlInventory`` por otra implementación
de ``InventoryRepository``.
"""

import asyncio
import contextlib
import logging

from backend.adapter.gemini_generator import GeminiImageGenerator
from backend.adapter.memory_stores import InMemoryJobStore, InMemorySessionStore
from backend.adapter.simulated_generator import SimulatedImageGenerator
from backend.adapter.sql.engine import create_db_engine
from backend.adapter.sql.sql_inventory import SqlInventory
from backend.config import Settings
from backend.port.image_generator import ImageGenerator
from backend.port.inventory import InventoryRepository
from backend.service.body_zones import BodyZoneResolver
from backend.service.catalog_service import CatalogService, ThumbnailCache
from backend.service.fitting_service import FittingService
from backend.service.generation_service import GenerationService
from backend.service.photo import PhotoRules, PhotoService
from backend.service.session_service import SessionService
from backend.service.try_on import TryOnPreparer

logger = logging.getLogger(__name__)


def _build_generator(settings: Settings) -> ImageGenerator:
    match settings.generator_provider:
        case "gemini":
            api_key = settings.gemini_api_key.get_secret_value().strip() if settings.gemini_api_key else ""
            if not api_key or api_key.startswith("<"):  # vacía o el valor de ejemplo sin editar
                raise RuntimeError(
                    "Falta una clave válida en PINTAPP_GEMINI_API_KEY (backend/.env). Para "
                    "desarrollar sin gastar en la IA usa PINTAPP_GENERATOR_PROVIDER=simulated."
                )
            return GeminiImageGenerator(
                api_key=api_key,
                model=settings.gemini_model,
                image_size=settings.gemini_image_size,
                thinking_level=settings.gemini_thinking_level,
                request_timeout_seconds=settings.gemini_request_timeout_seconds,
                http_attempts=settings.gemini_http_attempts,
                base_url=settings.gemini_base_url,
            )
        case "simulated":
            return SimulatedImageGenerator(
                min_seconds=settings.sim_min_seconds,
                max_seconds=settings.sim_max_seconds,
                failure_rate=settings.sim_failure_rate,
            )


class Container:
    def __init__(
        self,
        settings: Settings,
        *,
        inventory: InventoryRepository | None = None,
        generator: ImageGenerator | None = None,
    ) -> None:
        self.settings = settings
        self.inventory: InventoryRepository = inventory or SqlInventory(create_db_engine(settings))
        self.generator: ImageGenerator = generator or _build_generator(settings)
        resolver = BodyZoneResolver.from_file(settings.category_zones_path)
        session_store = InMemorySessionStore()

        self.generation = GenerationService(
            jobs=InMemoryJobStore(),
            generator=self.generator,
            preparer=TryOnPreparer(
                self.inventory, ai_input_max_side_px=settings.ai_input_max_side_px
            ),
            workers=settings.generation_workers,
            queue_max=settings.generation_queue_max,
            timeout_seconds=settings.generation_timeout_seconds,
            max_retries=settings.generation_max_retries,
        )
        self.sessions = SessionService(
            session_store,
            idle_ttl_seconds=settings.session_idle_ttl_seconds,
            max_lifetime_seconds=settings.session_max_lifetime_seconds,
            max_active=settings.session_max_active,
            on_close=[self.generation.purge_session],
        )
        self.catalog = CatalogService(
            self.inventory,
            resolver,
            thumbnail_max_side_px=settings.thumbnail_max_side_px,
            cache=ThumbnailCache(
                max_entries=settings.thumbnail_cache_max_entries,
                ttl_seconds=settings.thumbnail_cache_ttl_seconds,
            ),
        )
        self.fitting = FittingService(
            self.inventory, resolver, session_store, max_items=settings.generation_max_items
        )
        self.photos = PhotoService(
            PhotoRules(
                max_pixels=settings.photo_max_pixels,
                min_side_px=settings.photo_min_side_px,
                max_side_px=settings.photo_max_side_px,
                jpeg_quality=settings.photo_jpeg_quality,
            )
        )
        self._cleanup_task: asyncio.Task[None] | None = None

    async def start(self) -> None:
        self.generation.start()
        self._cleanup_task = asyncio.create_task(self._cleanup_loop(), name="session-cleanup")

    async def stop(self) -> None:
        if self._cleanup_task is not None:
            self._cleanup_task.cancel()
            with contextlib.suppress(asyncio.CancelledError):
                await self._cleanup_task
        await self.generation.stop()
        await self.generator.aclose()
        await self.inventory.aclose()

    async def _cleanup_loop(self) -> None:
        while True:
            await asyncio.sleep(self.settings.session_cleanup_interval_seconds)
            try:
                await self.sessions.purge_expired()
            except Exception:
                logger.exception("Falló la limpieza de sesiones expiradas")
