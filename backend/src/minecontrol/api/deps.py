"""FastAPI dependencies giving routes typed access to application services."""

from fastapi import Request

from minecontrol.services.system_info import SystemInfoService


def get_system_info(request: Request) -> SystemInfoService:
    service: SystemInfoService = request.app.state.system_info
    return service


def get_started_at(request: Request) -> float:
    started_at: float = request.app.state.started_at
    return started_at
