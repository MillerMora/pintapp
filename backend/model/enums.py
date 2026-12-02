from enum import StrEnum


class BodyZone(StrEnum):
    """Zona del cuerpo donde va una prenda o accesorio (solo uno por zona)."""

    HEAD = "head"  # gorras, sombreros
    FACE = "face"  # gafas
    EARS = "ears"  # aretes
    NECK = "neck"  # collares, bufandas, corbatas
    UPPER_INNER = "upper_inner"  # camisas, camisetas, buzos
    UPPER_OUTER = "upper_outer"  # chaquetas, abrigos
    FULL_BODY = "full_body"  # vestidos, enterizos (ocupan parte superior e inferior)
    LOWER = "lower"  # pantalones, faldas, shorts
    WAIST = "waist"  # cinturones
    WRIST = "wrist"  # relojes, pulseras
    HANDS = "hands"  # anillos, guantes
    FEET = "feet"  # zapatos, tenis, botas


class GenerationStatus(StrEnum):
    QUEUED = "queued"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"
    TIMED_OUT = "timed_out"
