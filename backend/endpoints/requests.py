from typing import Any, Literal

from fastapi import Query, Request
from pydantic import BaseModel, Field

from adapters.services.romarr import romarr_service
from decorators.auth import protected_route
from handler.auth.constants import Scope
from utils.router import APIRouter

router = APIRouter(prefix="/requests", tags=["requests"])


class RequestGamePayload(BaseModel):
    game: str = Field(min_length=1, max_length=200)
    platform: str = Field(min_length=1, max_length=64)


class QueueActionPayload(BaseModel):
    index: int = Field(ge=0)
    action: Literal["retry", "remove"]


@protected_route(router.get, "/platforms", [Scope.ME_READ])
async def get_platforms(request: Request) -> list[dict[str, Any]]:
    return await romarr_service.list_platforms()


@protected_route(router.get, "/lookup", [Scope.ME_READ])
async def lookup_game(
    request: Request,
    q: str = Query(..., min_length=1, max_length=200),
    platform: str = Query(""),
) -> dict[str, Any]:
    return await romarr_service.lookup(q, platform)


@protected_route(router.post, "", [Scope.ME_WRITE])
async def request_game(
    request: Request, payload: RequestGamePayload
) -> dict[str, Any]:
    return await romarr_service.request_game(payload.game, payload.platform)


@protected_route(router.get, "/queue", [Scope.ME_READ])
async def get_queue(request: Request) -> dict[str, Any]:
    return await romarr_service.get_queue()


@protected_route(router.post, "/queue/action", [Scope.ME_WRITE])
async def queue_action(
    request: Request, payload: QueueActionPayload
) -> dict[str, Any]:
    return await romarr_service.queue_action(payload.index, payload.action)


@protected_route(router.post, "/import", [Scope.ME_WRITE])
async def import_completed(request: Request) -> dict[str, Any]:
    return await romarr_service.import_completed()


@protected_route(router.get, "/wanted", [Scope.ME_READ])
async def get_wanted(request: Request) -> dict[str, Any]:
    return await romarr_service.get_wanted()


@protected_route(router.delete, "/wanted", [Scope.ME_WRITE])
async def remove_wanted(
    request: Request,
    game: str = Query(..., min_length=1, max_length=200),
    platform: str = Query(..., min_length=1, max_length=64),
) -> dict[str, Any]:
    return await romarr_service.unwant(game, platform)


@protected_route(router.get, "/history", [Scope.ME_READ])
async def get_history(
    request: Request, limit: int = Query(50, ge=1, le=200)
) -> dict[str, Any]:
    return await romarr_service.get_history(limit)


@protected_route(router.get, "/counts", [Scope.ME_READ])
async def get_counts(request: Request) -> dict[str, Any]:
    return await romarr_service.get_counts()
