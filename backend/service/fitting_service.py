"""Lista de prendas del probador de una sesión (una prenda por zona, con capas válidas)."""

from backend.model.errors import (
    FittingItemNotFoundError,
    FittingLimitReachedError,
    GarmentNotFoundError,
    GarmentOutOfStockError,
    ZoneOccupiedError,
)
from backend.model.session import ClientSession, FittingItem
from backend.port.inventory import InventoryRepository
from backend.port.stores import SessionStore
from backend.service.body_zones import LAYER_ORDER, BodyZoneResolver, blocking_zones


class FittingService:
    def __init__(
        self,
        inventory: InventoryRepository,
        resolver: BodyZoneResolver,
        store: SessionStore,
        *,
        max_items: int,
    ) -> None:
        self._inventory = inventory
        self._resolver = resolver
        self._store = store
        self._max_items = max_items

    async def add(
        self, session: ClientSession, garment_id: int, *, replace: bool = False
    ) -> FittingItem:
        garment = await self._inventory.get_garment(garment_id)
        if garment is None:
            raise GarmentNotFoundError(garment_id=garment_id)
        if not garment.available:
            raise GarmentOutOfStockError(garment_id=garment_id)
        zone = self._resolver.resolve(garment)

        # Prendas que estorban: la que ya ocupa la zona o las incompatibles (vestido vs.
        # camisa/pantalón). Volver a agregar la misma prenda no estorba: es idempotente.
        blocking = [
            item
            for item_zone, item in session.fitting.items()
            if item_zone in blocking_zones(zone) and item.garment.id != garment.id
        ]
        if blocking and not replace:
            raise ZoneOccupiedError(
                zone=zone.value,
                blocked_by=[
                    {"garment_id": b.garment.id, "name": b.garment.name, "zone": b.zone.value}
                    for b in blocking
                ],
            )

        already_there = session.fitting.get(zone)
        replaces_itself = already_there is not None and already_there.garment.id == garment.id
        remaining = len(session.fitting) - len(blocking) - (1 if replaces_itself else 0)
        if remaining >= self._max_items:
            raise FittingLimitReachedError(max_items=self._max_items)

        for item in blocking:
            del session.fitting[item.zone]
        item = FittingItem(garment=garment, zone=zone)
        session.fitting[zone] = item
        await self._store.save(session)
        return item

    async def remove(self, session: ClientSession, garment_id: int) -> None:
        for zone, item in session.fitting.items():
            if item.garment.id == garment_id:
                del session.fitting[zone]
                await self._store.save(session)
                return
        raise FittingItemNotFoundError(garment_id=garment_id)

    @staticmethod
    def items(session: ClientSession) -> list[FittingItem]:
        return [session.fitting[zone] for zone in LAYER_ORDER if zone in session.fitting]
