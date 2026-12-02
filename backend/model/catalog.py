from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class Garment:
    """Una prenda o accesorio concreto del catálogo (una fila de la tabla ``prenda``).

    Cada fila tiene una sola talla: la misma prenda en otra talla es otra fila.
    """

    id: int
    name: str
    description: str
    size: str
    color: str
    price: int
    available: bool  # "hay en stock": columna ``prenda.estado``
    categories: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Category:
    name: str
    garment_count: int


@dataclass(frozen=True, slots=True)
class StoredImage:
    """Imagen tal como está guardada en la BD (sin validar)."""

    data: bytes
    declared_type: str | None = None
