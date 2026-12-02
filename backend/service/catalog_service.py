import asyncio
import time
from collections import OrderedDict
from collections.abc import Callable
from dataclasses import dataclass

from backend.model.catalog import Category, Garment
from backend.model.enums import BodyZone
from backend.model.errors import GarmentImageMissingError, GarmentNotFoundError
from backend.port.inventory import GarmentFilter, InventoryRepository
from backend.service.body_zones import BodyZoneResolver
from backend.service.images import make_thumbnail


@dataclass(frozen=True, slots=True)
class CatalogEntry:
    garment: Garment
    zone: BodyZone | None  # None = su categoría no se puede probar


class ThumbnailCache:
    """Caché en memoria (LRU con vencimiento) de miniaturas, para no leer y reducir el
    BLOB de la BD cada vez que el frontend dibuja el catálogo."""

    def __init__(
        self, *, max_entries: int, ttl_seconds: float, clock: Callable[[], float] = time.monotonic
    ) -> None:
        self._max = max_entries
        self._ttl = ttl_seconds
        self._clock = clock
        self._items: OrderedDict[int, tuple[float, bytes]] = OrderedDict()

    def get(self, key: int) -> bytes | None:
        entry = self._items.get(key)
        if entry is None:
            return None
        expires, data = entry
        if expires < self._clock():
            del self._items[key]
            return None
        self._items.move_to_end(key)
        return data

    def put(self, key: int, data: bytes) -> None:
        if self._max <= 0:
            return
        self._items[key] = (self._clock() + self._ttl, data)
        self._items.move_to_end(key)
        while len(self._items) > self._max:
            self._items.popitem(last=False)


class CatalogService:
    def __init__(
        self,
        inventory: InventoryRepository,
        resolver: BodyZoneResolver,
        *,
        thumbnail_max_side_px: int,
        cache: ThumbnailCache,
    ) -> None:
        self._inventory = inventory
        self._resolver = resolver
        self._thumb_side = thumbnail_max_side_px
        self._cache = cache

    async def categories(self) -> list[Category]:
        return await self._inventory.list_categories()

    async def garments(
        self, flt: GarmentFilter, *, limit: int, offset: int
    ) -> tuple[list[CatalogEntry], int]:
        page = await self._inventory.list_garments(flt, limit=limit, offset=offset)
        return [self._entry(g) for g in page.items], page.total

    async def garment(self, garment_id: int) -> CatalogEntry:
        garment = await self._inventory.get_garment(garment_id)
        if garment is None:
            raise GarmentNotFoundError(garment_id=garment_id)
        return self._entry(garment)

    async def thumbnail(self, garment_id: int) -> bytes:
        cached = self._cache.get(garment_id)
        if cached is not None:
            return cached
        stored = await self._inventory.get_garment_image(garment_id)
        if stored is None or not stored.data:
            raise GarmentImageMissingError(garment_id=garment_id)
        try:
            data = await asyncio.to_thread(make_thumbnail, stored.data, max_side=self._thumb_side)
        except GarmentImageMissingError as exc:
            raise GarmentImageMissingError(garment_id=garment_id) from exc
        self._cache.put(garment_id, data)
        return data

    def _entry(self, garment: Garment) -> CatalogEntry:
        return CatalogEntry(garment=garment, zone=self._resolver.zone_for(garment.categories))
