"""HTTP client for the Pintapp backend API."""

import json
import os
from urllib.error import HTTPError, URLError
from urllib.parse import urlencode
from urllib.request import Request, urlopen


class ApiError(Exception):
    def __init__(
        self,
        message: str,
        *,
        status_code: int | None = None,
        code: str | None = None,
        details: dict | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.details = details or {}


class PintappApi:
    def __init__(self, base_url: str | None = None, timeout: float = 10.0) -> None:
        self.base_url = (
            base_url or os.environ.get("PINTAPP_API_URL", "http://127.0.0.1:8000")
        ).rstrip("/")
        self.timeout = timeout

    def _request(
        self,
        method: str,
        path: str,
        *,
        token: str | None = None,
        body: bytes | None = None,
        content_type: str | None = None,
        expect_json: bool = True,
    ):
        headers = {"Accept": "application/json"}
        if token:
            headers["X-Session-Token"] = token
        if content_type:
            headers["Content-Type"] = content_type
        request = Request(
            f"{self.base_url}{path}",
            data=body,
            headers=headers,
            method=method,
        )

        try:
            with urlopen(request, timeout=self.timeout) as response:
                data = response.read()
        except HTTPError as error:
            try:
                payload = json.loads(error.read())
                api_error = payload.get("error", {})
            except (json.JSONDecodeError, AttributeError):
                api_error = {}
            raise ApiError(
                api_error.get("message", f"El servidor respondió HTTP {error.code}."),
                status_code=error.code,
                code=api_error.get("code"),
                details=api_error.get("details"),
            ) from error
        except URLError as error:
            raise ApiError(
                f"No se pudo conectar con el backend en {self.base_url}: {error.reason}"
            ) from error

        if not data:
            return None
        if not expect_json:
            return data
        try:
            return json.loads(data)
        except json.JSONDecodeError as error:
            raise ApiError("El backend devolvió una respuesta JSON inválida.") from error

    def create_session(self) -> dict:
        return self._request("POST", "/api/v1/sessions")

    def answer_consent(self, token: str, accepted: bool) -> dict | None:
        return self._request(
            "PUT",
            "/api/v1/sessions/me/consent",
            token=token,
            body=json.dumps({"accepted": accepted}).encode("utf-8"),
            content_type="application/json",
        )

    def end_session(self, token: str) -> None:
        self._request("DELETE", "/api/v1/sessions/me", token=token)

    def upload_photo(self, token: str, photo: bytes) -> dict:
        return self._request(
            "PUT",
            "/api/v1/sessions/me/photo",
            token=token,
            body=photo,
            content_type="image/jpeg",
        )

    def get_categories(self, token: str) -> list[dict]:
        return self._request("GET", "/api/v1/catalog/categories", token=token)

    def get_garments(
        self,
        token: str,
        *,
        category: str | None = None,
        limit: int = 20,
        offset: int = 0,
    ) -> dict:
        query = urlencode(
            {key: value for key, value in {
                "category": category,
                "limit": limit,
                "offset": offset,
            }.items() if value is not None}
        )
        return self._request(
            "GET", f"/api/v1/catalog/garments?{query}", token=token
        )

    def get_garment_image(self, token: str, garment_id: int) -> bytes:
        return self._request(
            "GET",
            f"/api/v1/catalog/garments/{garment_id}/image",
            token=token,
            expect_json=False,
        )

    def get_fitting(self, token: str) -> dict:
        return self._request("GET", "/api/v1/sessions/me/fitting", token=token)

    def add_to_fitting(
        self, token: str, garment_id: int, *, replace: bool = False
    ) -> dict:
        return self._request(
            "POST",
            "/api/v1/sessions/me/fitting",
            token=token,
            body=json.dumps(
                {"garment_id": garment_id, "replace": replace}
            ).encode("utf-8"),
            content_type="application/json",
        )

    def remove_from_fitting(self, token: str, garment_id: int) -> None:
        self._request(
            "DELETE",
            f"/api/v1/sessions/me/fitting/{garment_id}",
            token=token,
        )

    def finalize_generation(self, token: str) -> dict:
        return self._request(
            "POST", "/api/v1/sessions/me/generations", token=token
        )

    def get_generation(self, token: str, job_id: str) -> dict:
        return self._request(
            "GET",
            f"/api/v1/sessions/me/generations/{job_id}",
            token=token,
        )

    def get_generation_image(self, token: str, job_id: str) -> bytes:
        return self._request(
            "GET",
            f"/api/v1/sessions/me/generations/{job_id}/image",
            token=token,
            expect_json=False,
        )

    def retry_generation(self, token: str, job_id: str) -> dict:
        return self._request(
            "POST",
            f"/api/v1/sessions/me/generations/{job_id}/retry",
            token=token,
        )
