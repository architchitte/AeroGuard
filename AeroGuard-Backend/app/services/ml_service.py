import logging
from typing import Any, Dict, List, Optional

import httpx

from app.core.config import Settings

logger = logging.getLogger(__name__)


class MLServiceError(Exception):
    def __init__(self, status_code: int, detail: str):
        super().__init__(detail)
        self.status_code = status_code
        self.detail = detail


class MLServiceClient:
    def __init__(self, settings: Settings):
        self._settings = settings
        self._client: Optional[httpx.AsyncClient] = None

    async def start(self) -> None:
        base_url = (self._settings.ML_SERVICE_URL or "").strip().rstrip("/")
        if not base_url:
            logger.warning("ML_SERVICE_URL is not configured; ML-backed endpoints will be unavailable.")
            return

        timeout = httpx.Timeout(
            self._settings.ML_SERVICE_TIMEOUT_SECONDS,
            connect=self._settings.ML_SERVICE_CONNECT_TIMEOUT_SECONDS,
        )
        headers = {}
        if self._settings.ML_SERVICE_API_KEY:
            headers["Authorization"] = f"Bearer {self._settings.ML_SERVICE_API_KEY}"
        self._client = httpx.AsyncClient(base_url=base_url, timeout=timeout, headers=headers)

    async def close(self) -> None:
        if self._client is not None:
            await self._client.aclose()
            self._client = None

    async def _request(
        self,
        method: str,
        path: str,
        *,
        params: Optional[Dict[str, Any]] = None,
        json: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if self._client is None:
            raise MLServiceError(
                503,
                "ML inference is not configured. Set ML_SERVICE_URL and ML_SERVICE_API_KEY.",
            )

        try:
            response = await self._client.request(method, path, params=params, json=json)
        except httpx.TimeoutException as exc:
            logger.warning("ML service request timed out at %s", path)
            raise MLServiceError(
                504,
                "ML service timed out, possibly while waking from a cold start. Please try again.",
            ) from exc
        except httpx.RequestError as exc:
            logger.warning("ML service request failed at %s: %s", path, exc)
            raise MLServiceError(503, "ML inference service is temporarily unavailable.") from exc

        try:
            payload = response.json()
        except ValueError as exc:
            logger.error("ML service returned invalid JSON at %s (HTTP %s)", path, response.status_code)
            raise MLServiceError(502, "ML inference service returned an invalid response.") from exc

        if response.is_error:
            detail = payload.get("detail") if isinstance(payload, dict) else None
            if isinstance(detail, (dict, list)):
                message = str(detail)
            else:
                message = str(detail or f"ML inference service returned HTTP {response.status_code}.")
            status_code = 422 if response.status_code == 422 else (
                502 if response.status_code < 500 else 503
            )
            logger.warning("ML service returned HTTP %s at %s: %s", response.status_code, path, message)
            raise MLServiceError(status_code, message)

        if not isinstance(payload, dict):
            raise MLServiceError(502, "ML inference service returned an unexpected response.")
        return payload

    async def readiness(self) -> Dict[str, Any]:
        return await self._request("GET", "/health/ready")

    async def predict(self, features: List[List[float]]) -> Dict[str, Any]:
        return await self._request("POST", "/predict", json={"features": features})

    async def forecast(self, **payload: Any) -> Dict[str, Any]:
        return await self._request("POST", "/predict/forecast", json=payload)

    async def explain(self, **payload: Any) -> Dict[str, Any]:
        return await self._request("POST", "/predict/xai", json=payload)

    async def models(self) -> Dict[str, Any]:
        return await self._request("GET", "/models")

    async def reload_models(self) -> Dict[str, Any]:
        return await self._request("POST", "/models/reload")

    async def historical_series(self, days: int) -> List[Dict[str, Any]]:
        payload = await self._request("GET", "/predict/historical-series", params={"days": days})
        series = payload.get("series")
        if not isinstance(series, list):
            raise MLServiceError(502, "ML inference service returned an invalid historical series.")
        return series
