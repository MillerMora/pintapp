"""Zonas del cuerpo: a qué zona pertenece cada prenda y qué combinaciones son válidas.

Reglas del probador:
  * Una prenda por zona (no dos pantalones, no dos abrigos).
  * Las capas respetan el orden lógico: lo de abajo se "viste" primero y lo de encima
    después (el abrigo va sobre la camiseta, nunca al revés; los accesorios van al final).
  * Un vestido o enterizo ocupa a la vez la parte superior e inferior, así que no se puede
    combinar con camisa ni pantalón.
"""

import json
import logging
from collections.abc import Iterable, Mapping
from pathlib import Path

from backend.model.catalog import Garment
from backend.model.enums import BodyZone
from backend.model.errors import UnsupportedCategoryError
from backend.model.text import normalize_text

logger = logging.getLogger(__name__)

# De adentro hacia afuera: en este orden se describen las capas a la IA.
LAYER_ORDER: tuple[BodyZone, ...] = (
    BodyZone.FULL_BODY,
    BodyZone.LOWER,
    BodyZone.UPPER_INNER,
    BodyZone.WAIST,
    BodyZone.UPPER_OUTER,
    BodyZone.FEET,
    BodyZone.HANDS,
    BodyZone.WRIST,
    BodyZone.NECK,
    BodyZone.EARS,
    BodyZone.FACE,
    BodyZone.HEAD,
)

_CONFLICTS: dict[BodyZone, frozenset[BodyZone]] = {
    BodyZone.FULL_BODY: frozenset({BodyZone.UPPER_INNER, BodyZone.LOWER}),
    BodyZone.UPPER_INNER: frozenset({BodyZone.FULL_BODY}),
    BodyZone.LOWER: frozenset({BodyZone.FULL_BODY}),
}


def blocking_zones(zone: BodyZone) -> frozenset[BodyZone]:
    """Zonas que impiden agregar una prenda en ``zone`` (la propia y sus incompatibles)."""
    return frozenset({zone}) | _CONFLICTS.get(zone, frozenset())


def layer_index(zone: BodyZone) -> int:
    return LAYER_ORDER.index(zone)


class BodyZoneResolver:
    """Traduce las categorías de una prenda (nombres libres de la BD) a una zona."""

    def __init__(self, mapping: Mapping[BodyZone, Iterable[str]]) -> None:
        by_category: dict[str, BodyZone] = {}
        for zone, names in mapping.items():
            for name in names:
                key = normalize_text(name)
                if by_category.setdefault(key, zone) is not zone:
                    raise ValueError(
                        f"La categoría '{name}' está asignada a dos zonas distintas en el mapa"
                    )
        self._by_category = by_category

    @classmethod
    def from_file(cls, path: Path) -> "BodyZoneResolver":
        raw = json.loads(path.read_text(encoding="utf-8"))
        mapping: dict[BodyZone, list[str]] = {}
        for key, names in raw.items():
            if key.startswith("_"):
                continue
            try:
                zone = BodyZone(key)
            except ValueError:
                valid = ", ".join(z.value for z in BodyZone)
                raise ValueError(f"Zona desconocida '{key}' en {path.name}. Válidas: {valid}") from None
            if not isinstance(names, list) or not all(isinstance(n, str) for n in names):
                raise ValueError(f"La zona '{key}' debe ser una lista de nombres de categoría")
            mapping[zone] = names
        return cls(mapping)

    def zone_for(self, categories: Iterable[str]) -> BodyZone | None:
        """Zona de la primera categoría reconocida; ``None`` si ninguna se puede probar."""
        found = [
            zone for name in categories if (zone := self._by_category.get(normalize_text(name)))
        ]
        if len(set(found)) > 1:
            logger.warning("Categorías que apuntan a zonas distintas %s: se usa la primera", found)
        return found[0] if found else None

    def resolve(self, garment: Garment) -> BodyZone:
        zone = self.zone_for(garment.categories)
        if zone is None:
            raise UnsupportedCategoryError(
                garment_id=garment.id, categories=list(garment.categories)
            )
        return zone
