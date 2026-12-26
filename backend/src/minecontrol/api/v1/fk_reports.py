"""The scores of the Fallen Kingdom games: the running one, and the finished ones (ADR 0068)."""

from typing import Annotated, Any

from fastapi import APIRouter, Path

from minecontrol.api.v1.fallen_kingdom import FkDep
from minecontrol.api.v1.servers import ServerId
from minecontrol.schemas.errors import ErrorResponse
from minecontrol.schemas.fk_reports import FkReportsView, FkWinnerUpdate

router = APIRouter(prefix="/servers/{server_id}/fk/reports", tags=["fallen-kingdom"])

ReportId = Annotated[int, Path(ge=1, description="Report identifier")]


def _refusals(missing: str, conflict: str = "") -> dict[int | str, dict[str, Any]]:
    found: dict[int | str, dict[str, Any]] = {404: {"model": ErrorResponse, "description": missing}}
    if conflict:
        found[409] = {"model": ErrorResponse, "description": conflict}
    return found


_SERVER = "server_not_found, not_fallen_kingdom"


@router.get(
    "",
    summary="The scores of the running game and of the last finished ones",
    responses=_refusals(_SERVER),
)
def get_fk_reports(server_id: ServerId, service: FkDep) -> FkReportsView:
    return FkReportsView.build(*service.reports(server_id))


@router.post(
    "",
    summary="Keep the scores of a game its server was stopped during",
    responses=_refusals(_SERVER, "server_running, fk_no_scores"),
)
def keep_fk_report(server_id: ServerId, service: FkDep) -> FkReportsView:
    service.keep_report(server_id)
    return FkReportsView.build(*service.reports(server_id))


@router.put(
    "/{report_id}/winner",
    summary="Name the winner of a finished game, or none",
    responses={
        **_refusals("fk_report_missing"),
        422: {"model": ErrorResponse, "description": "fk_report_team"},
    },
)
def put_fk_winner(
    server_id: ServerId, report_id: ReportId, body: FkWinnerUpdate, service: FkDep
) -> FkReportsView:
    service.choose_winner(server_id, report_id, body.winner)
    return FkReportsView.build(*service.reports(server_id))


@router.post(
    "/{report_id}/announce",
    status_code=204,
    summary="Tell the players the result, in the game's chat",
    responses=_refusals("fk_report_missing", "server_not_running, server_starting"),
)
def announce_fk_report(server_id: ServerId, report_id: ReportId, service: FkDep) -> None:
    service.announce_report(server_id, report_id)


@router.delete(
    "/{report_id}",
    status_code=204,
    summary="Delete a finished game's scores",
    responses=_refusals("fk_report_missing"),
)
def delete_fk_report(server_id: ServerId, report_id: ReportId, service: FkDep) -> None:
    service.delete_report(server_id, report_id)
