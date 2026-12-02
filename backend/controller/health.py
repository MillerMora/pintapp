from fastapi import APIRouter
from fastapi.responses import JSONResponse

from backend import __version__
from backend.controller.deps import ContainerDep
from backend.controller.schemas import HealthOut

router = APIRouter(tags=["Sistema"])


@router.get("/health", response_model=HealthOut, responses={503: {"model": HealthOut}})
async def health(container: ContainerDep):
    database = "ok" if await container.inventory.check_connection() else "unavailable"
    healthy = database == "ok"
    payload = HealthOut(
        status="ok" if healthy else "degraded",
        version=__version__,
        database=database,
        generator=container.settings.generator_provider,
    )
    return payload if healthy else JSONResponse(status_code=503, content=payload.model_dump())
