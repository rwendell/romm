from typing import Any, cast

import httpx2
from fastapi import HTTPException, status

from config import ROMARR_API_KEY, ROMARR_ENABLED, ROMARR_URL
from logger.logger import log
from utils.context import ctx_httpx_client

ROMARR_KEY_HEADER = "X-Api-Key"
ROMARR_TIMEOUT_SECONDS = 15
# A request runs an indexer search before it answers.
ROMARR_REQUEST_TIMEOUT_SECONDS = 120


class RomarrService:
    """Thin server-side client for ROMarr's request API.

    The browser never sees ROMARR_API_KEY; every call goes through RomM's
    authenticated endpoints.
    """

    @property
    def enabled(self) -> bool:
        return ROMARR_ENABLED

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: dict[str, Any] | None = None,
        json: dict[str, Any] | None = None,
        request_timeout: int = ROMARR_TIMEOUT_SECONDS,
    ) -> Any:
        if not ROMARR_ENABLED:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="ROMarr is not configured",
            )

        client = ctx_httpx_client.get()
        try:
            response = await client.request(
                method,
                f"{ROMARR_URL}{path}",
                params=params,
                json=json,
                headers={ROMARR_KEY_HEADER: ROMARR_API_KEY or ""},
                timeout=request_timeout,
            )
            response.raise_for_status()
        except httpx2.HTTPStatusError as exc:
            code = exc.response.status_code
            log.warning("ROMarr %s %s answered %s", method, path, code)
            if code == 404:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="ROMarr resource not found",
                ) from exc
            if code in (401, 403):
                raise HTTPException(
                    status_code=status.HTTP_502_BAD_GATEWAY,
                    detail="ROMarr rejected the configured credentials",
                ) from exc
            if code == 429:
                raise HTTPException(
                    status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                    detail="ROMarr is rate limiting requests",
                ) from exc
            detail = "ROMarr returned an error"
            try:
                body = exc.response.json()
                if isinstance(body, dict) and isinstance(body.get("error"), str):
                    detail = body["error"][:300]
            except ValueError:
                pass
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=detail,
            ) from exc
        except httpx2.TransportError as exc:
            log.warning(
                "ROMarr %s %s unreachable: %s", method, path, type(exc).__name__
            )
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Can't reach ROMarr",
            ) from exc

        try:
            return response.json()
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail="ROMarr returned invalid JSON",
            ) from exc

    async def list_platforms(self) -> list[dict[str, Any]]:
        return cast(list[dict[str, Any]], await self._request("GET", "/api/platforms"))

    async def lookup(self, query: str, platform: str = "") -> dict[str, Any]:
        params = {"q": query}
        if platform:
            params["platform"] = platform
        return cast(
            dict[str, Any],
            await self._request("GET", "/api/v1/lookup", params=params),
        )

    async def request_game(self, game: str, platform: str) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._request(
                "POST",
                "/api/request",
                json={"game": game, "platform": platform},
                request_timeout=ROMARR_REQUEST_TIMEOUT_SECONDS,
            ),
        )

    async def get_queue(self) -> dict[str, Any]:
        return cast(dict[str, Any], await self._request("GET", "/api/v1/queue"))

    async def queue_action(self, index: int, action: str) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._request(
                "POST",
                "/api/v1/queue/action",
                json={"index": index, "action": action},
            ),
        )

    async def import_completed(self) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._request(
                "POST",
                "/api/v1/command",
                json={"name": "ImportCompleted"},
            ),
        )

    async def get_wanted(self) -> dict[str, Any]:
        return cast(
            dict[str, Any], await self._request("GET", "/api/v1/wanted/missing")
        )

    async def unwant(self, game: str, platform: str) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._request(
                "DELETE",
                "/api/v1/wanted/missing",
                params={"game": game, "platform": platform},
            ),
        )

    async def get_history(self, limit: int = 50) -> dict[str, Any]:
        return cast(
            dict[str, Any],
            await self._request("GET", "/api/v1/history", params={"limit": limit}),
        )

    async def get_counts(self) -> dict[str, Any]:
        return cast(dict[str, Any], await self._request("GET", "/api/v1/system/counts"))


romarr_service = RomarrService()
