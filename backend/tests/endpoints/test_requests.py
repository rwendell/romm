from unittest.mock import AsyncMock

from fastapi import status

from adapters.services.romarr import romarr_service


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


class TestRequestsAuth:
    def test_requires_auth(self, client):
        response = client.get("/api/requests/platforms")
        assert response.status_code == status.HTTP_401_UNAUTHORIZED


class TestRequestsProxy:
    def test_lists_platforms(self, client, access_token, mocker):
        mocker.patch.object(
            romarr_service,
            "list_platforms",
            AsyncMock(return_value=[{"slug": "snes", "name": "Super Nintendo"}]),
        )

        response = client.get(
            "/api/requests/platforms", headers=_auth(access_token)
        )

        assert response.status_code == status.HTTP_200_OK
        assert response.json() == [{"slug": "snes", "name": "Super Nintendo"}]

    def test_reports_unconfigured_romarr(
        self, client, access_token, mocker
    ):
        mocker.patch("adapters.services.romarr.ROMARR_ENABLED", False)

        response = client.get(
            "/api/requests/platforms", headers=_auth(access_token)
        )

        assert response.status_code == status.HTTP_503_SERVICE_UNAVAILABLE
        assert response.json()["detail"] == "ROMarr is not configured"
