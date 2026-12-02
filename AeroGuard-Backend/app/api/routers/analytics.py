import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies import get_ml_service
from app.services.ml_service import MLServiceClient, MLServiceError
from app.services.waqi_service import fetch_realtime_aqi, get_causal_daily_aqi_from_waqi

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/analytics", tags=["XAI Analytics"])


@router.get("/xai")
async def get_xai_analytics(
    city: str = Query(default="Mumbai", min_length=1, max_length=100),
    aqi: Optional[float] = Query(default=None, ge=0.0, le=1000.0),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    """
    Compute genuine Explainable AI (XAI) attributions for the city's forecast using
    XGBoost TreeSHAP (pred_contribs) and live WAQI pollutant measurements.
    """
    clean_city = city.strip()
    causal_hist = None
    pollutants = None
    resolved_aqi = aqi
    resolved_city = clean_city

    try:
        waqi_data = await fetch_realtime_aqi(city=clean_city)
        resolved_city = waqi_data.get("station") or clean_city
        if resolved_aqi is None:
            resolved_aqi = waqi_data.get("aqi")
        pollutants = waqi_data.get("pollutants")
        causal_hist = [val for _, val in get_causal_daily_aqi_from_waqi(waqi_data)]
    except HTTPException as exc:
        if resolved_aqi is None:
            raise exc
        logger.info("WAQI unavailable during XAI lookup for %s; using provided AQI=%.1f", clean_city, resolved_aqi)

    if resolved_aqi is None:
        raise HTTPException(status_code=503, detail=f"No live AQI available to compute XAI for {clean_city}.")

    try:
        response = await ml_service.explain(
            city=resolved_city,
            current_aqi=float(resolved_aqi),
            causal_daily_aqi=causal_hist,
            pollutants=pollutants,
        )
        result = response.get("prediction")
        if not isinstance(result, dict):
            raise MLServiceError(502, "ML inference service returned an invalid XAI payload.")
        return {"status": "success", **result}
    except MLServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except RuntimeError as re_err:
        raise HTTPException(status_code=503, detail=str(re_err))
    except Exception as exc:
        logger.exception("XAI computation failed for %s", clean_city)
        raise HTTPException(status_code=500, detail=f"XAI computation failed: {exc}")
