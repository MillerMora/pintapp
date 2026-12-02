"""Puerto de inventario: lo que PintApp necesita saber del catálogo y las existencias.

PintApp NO administra inventario: lo consulta. Cualquier fuente (la BD de la tienda, su
API de e-commerce) se conecta implementando esta interfaz. Es de solo lectura a propósito.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass

from backend.model.catalog import Category, Garment, StoredImage


@dataclass(frozen=True, slots=True)
class GarmentFilter:
    category: str | None = None
    size: str | None = None
    color: str | None = None
    in_stock_only: bool = True


@dataclass(frozen=True, slots=True)
class GarmentPage:
    items: tuple[Garment, ...]
    total: int


class InventoryRepository(ABC):
    """Todos los métodos lanzan ``InventoryUnavailableError`` si la fuente no responde."""

    @abstractmethod
    async def list_categories(self) -> list[Category]:
        """Categorías con al menos una prenda disponible."""

    @abstractmethod
    async def list_garments(
        self, flt: GarmentFilter, *, limit: int, offset: int
    ) -> GarmentPage: ...

    @abstractmethod
    async def get_garment(self, garment_id: int) -> Garment | None: ...

    @abstractmethod
    async def get_garment_image(self, garment_id: int) -> StoredImage | None: ...

    @abstractmethod
    async def check_connection(self) -> bool: ...

    async def aclose(self) -> None:
        """Libera conexiones al apagar la app."""
        return None
