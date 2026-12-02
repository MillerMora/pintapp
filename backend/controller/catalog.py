from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response

from backend.controller.deps import ERR, SESSION_ERRORS, ContainerDep, current_session
from backend.controller.schemas import CategoryOut, GarmentListOut, GarmentOut
from backend.port.inventory import GarmentFilter

router = APIRouter(
    prefix="/api/v1/catalog",
    tags=["Catálogo"],
    dependencies=[Depends(current_session)],
    responses={**SESSION_ERRORS, 503: ERR},
)


@router.get("/categories", response_model=list[CategoryOut])
async def list_categories(container: ContainerDep):
    """Categorías con al menos una prenda disponible."""
    return [CategoryOut.from_domain(c) for c in await container.catalog.categories()]


@router.get("/garments", response_model=GarmentListOut)
async def list_garments(
    container: ContainerDep,
    category: Annotated[str | None, Query(max_length=100)] = None,
    size: Annotated[str | None, Query(max_length=10)] = None,
    color: Annotated[str | None, Query(max_length=50)] = None,
    in_stock: Annotated[bool, Query(description="Solo prendas disponibles")] = True,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    offset: Annotated[int, Query(ge=0)] = 0,
):
    """Prendas del catálogo; filtra por categoría, talla o color.

    La categoría no distingue mayúsculas ni tildes. En talla y color, la comparación solo
    ignora mayúsculas; las tildes dependen de la collation de la base de datos.
    """
    entries, total = await container.catalog.garments(
        GarmentFilter(category=category, size=size, color=color, in_stock_only=in_stock),
        limit=limit,
        offset=offset,
    )
    return GarmentListOut(
        items=[GarmentOut.from_entry(e) for e in entries], total=total, limit=limit, offset=offset
    )


@router.get("/garments/{garment_id}", response_model=GarmentOut, responses={404: ERR})
async def get_garment(garment_id: int, container: ContainerDep):
    return GarmentOut.from_entry(await container.catalog.garment(garment_id))


@router.get(
    "/garments/{garment_id}/image",
    response_class=Response,
    responses={200: {"content": {"image/jpeg": {}}}, 404: ERR},
)
async def get_garment_image(garment_id: int, container: ContainerDep):
    """Miniatura de la prenda (sale del BLOB de la BD, reducida y con caché en memoria)."""
    data = await container.catalog.thumbnail(garment_id)
    # Es una imagen de catálogo (no de una persona): se permite caché privada breve.
    return Response(
        content=data, media_type="image/jpeg", headers={"Cache-Control": "private, max-age=300"}
    )
