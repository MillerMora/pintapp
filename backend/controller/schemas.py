"""Contratos JSON de la API (lo que ve el frontend)."""

from typing import Any

from pydantic import BaseModel, Field

from backend.model.catalog import Category
from backend.model.generation import JobProgress
from backend.model.session import FittingItem
from backend.service.catalog_service import CatalogEntry


class ErrorBody(BaseModel):
    code: str
    message: str
    details: dict[str, Any] | None = None


class ErrorResponse(BaseModel):
    error: ErrorBody


# ---- Sistema ----
class HealthOut(BaseModel):
    status: str  # ok | degraded
    version: str
    database: str  # ok | unavailable
    generator: str  # gemini | simulated


# ---- Sesión ----
class TermsOut(BaseModel):
    version: str
    text: str


class SessionCreatedOut(BaseModel):
    token: str = Field(description="Credencial secreta: enviar en el encabezado X-Session-Token")
    expires_in_seconds: int
    terms: TermsOut


class SessionStatusOut(BaseModel):
    expires_in_seconds: int
    consent_accepted: bool
    has_photo: bool
    fitting_count: int
    active_job_id: str | None


class ConsentIn(BaseModel):
    accepted: bool


class PhotoOut(BaseModel):
    width: int
    height: int
    size_bytes: int


# ---- Catálogo ----
class GarmentOut(BaseModel):
    id: int
    name: str
    description: str
    size: str
    color: str
    price: int
    in_stock: bool = Field(description="True si hay existencias (columna prenda.estado)")
    categories: list[str]
    zone: str | None = Field(
        description="Zona del cuerpo donde va; null si su categoría no se puede probar"
    )
    tryable: bool = Field(description="False si la prenda no se puede agregar al probador")
    image_url: str = Field(description="Miniatura JPEG (requiere el mismo X-Session-Token)")

    @classmethod
    def from_entry(cls, entry: CatalogEntry) -> "GarmentOut":
        g = entry.garment
        return cls(
            id=g.id,
            name=g.name,
            description=g.description,
            size=g.size,
            color=g.color,
            price=g.price,
            in_stock=g.available,
            categories=list(g.categories),
            zone=entry.zone.value if entry.zone else None,
            tryable=entry.zone is not None and g.available,
            image_url=f"/api/v1/catalog/garments/{g.id}/image",
        )


class GarmentListOut(BaseModel):
    items: list[GarmentOut]
    total: int
    limit: int
    offset: int


class CategoryOut(BaseModel):
    name: str
    garment_count: int

    @classmethod
    def from_domain(cls, category: Category) -> "CategoryOut":
        return cls(name=category.name, garment_count=category.garment_count)


# ---- Probador ----
class FittingAddIn(BaseModel):
    garment_id: int = Field(ge=1)
    replace: bool = Field(
        default=False, description="Reemplazar las prendas que ocupan o estorban esa zona"
    )


class FittingItemOut(BaseModel):
    garment_id: int
    name: str
    categories: list[str]
    zone: str
    size: str
    color: str

    @classmethod
    def from_domain(cls, item: FittingItem) -> "FittingItemOut":
        g = item.garment
        return cls(
            garment_id=g.id,
            name=g.name,
            categories=list(g.categories),
            zone=item.zone.value,
            size=g.size,
            color=g.color,
        )


class FittingListOut(BaseModel):
    items: list[FittingItemOut]


# ---- Generación ----
class JobErrorOut(BaseModel):
    code: str
    message: str


class GenerationOut(BaseModel):
    job_id: str
    status: str = Field(description="queued | processing | completed | failed | timed_out")
    attempt: int
    max_attempts: int
    queue_position: int | None = Field(description="1 = el siguiente; solo mientras está en cola")
    elapsed_seconds: float = Field(description="Segundos desde que se pidió la imagen")
    timeout_seconds: float = Field(description="Tiempo máximo de procesamiento")
    can_retry: bool
    error: JobErrorOut | None

    @classmethod
    def from_progress(
        cls, progress: JobProgress, *, max_attempts: int, timeout_seconds: float
    ) -> "GenerationOut":
        job = progress.job
        error = (
            JobErrorOut(code=job.error_code, message=job.error_message or "")
            if job.error_code
            else None
        )
        return cls(
            job_id=job.id,
            status=job.status.value,
            attempt=job.attempt,
            max_attempts=max_attempts,
            queue_position=progress.queue_position,
            elapsed_seconds=round(progress.elapsed_seconds, 1),
            timeout_seconds=timeout_seconds,
            can_retry=progress.can_retry,
            error=error,
        )
