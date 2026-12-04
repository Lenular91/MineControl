from typing import Annotated

from fastapi import APIRouter, Depends

from minecontrol.api.deps import get_system_info
from minecontrol.schemas.system import SystemResponse
from minecontrol.services.system_info import SystemInfoService

router = APIRouter(tags=["system"])


@router.get("/system", summary="Host machine resources")
def get_system(service: Annotated[SystemInfoService, Depends(get_system_info)]) -> SystemResponse:
    # Sync route: psutil calls run in the thread pool, not on the event loop.
    return SystemResponse.model_validate(service.snapshot())
