from dataclasses import dataclass

from backend.model.catalog import Garment
from backend.model.enums import BodyZone, GenerationStatus
from backend.model.session import FittingItem, ProcessedPhoto


@dataclass(frozen=True, slots=True)
class GenerationInput:
    """Instantánea de lo que el cliente eligió al presionar "finalizar"."""

    photo: ProcessedPhoto
    items: tuple[FittingItem, ...]  # ya ordenadas por capa (de adentro hacia afuera)


# ---- Lo que recibe un generador de imágenes (independiente del proveedor) ----
@dataclass(frozen=True, slots=True)
class ReferenceImage:
    data: bytes
    media_type: str


@dataclass(frozen=True, slots=True)
class TryOnItem:
    garment: Garment
    zone: BodyZone
    image: ReferenceImage


@dataclass(frozen=True, slots=True)
class GenerationRequest:
    """Pedido completo para la IA.

    El orden importa: el prompt se refiere a "Image 1" (la persona) y a "Image 2..N"
    (las prendas, en el mismo orden de ``items``). Cada proveedor debe enviar las
    imágenes en ese orden.
    """

    person: ReferenceImage
    items: tuple[TryOnItem, ...]
    prompt: str
    scenario: str
    aspect_ratio: str  # por ejemplo "3:4"; el proveedor lo usa si lo soporta


@dataclass(frozen=True, slots=True)
class GeneratedImage:
    data: bytes
    media_type: str


@dataclass(slots=True)
class GenerationJob:
    id: str
    session_id: str
    sequence: int  # orden de llegada a la cola
    attempt: int
    input: GenerationInput
    created_at: float
    status: GenerationStatus = GenerationStatus.QUEUED
    started_at: float | None = None
    finished_at: float | None = None
    result: GeneratedImage | None = None
    error_code: str | None = None
    error_message: str | None = None
    error_retryable: bool = True


@dataclass(frozen=True, slots=True)
class JobProgress:
    """Vista de un trabajo para el cliente: lo que se puede saber con honestidad."""

    job: GenerationJob
    queue_position: int | None  # 1 = el siguiente en procesarse; None si ya no está en cola
    elapsed_seconds: float
    can_retry: bool
