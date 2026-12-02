import logging
from typing import Optional
from fastapi import APIRouter, Depends, HTTPException, Query

from app.api.dependencies import get_ml_service
from app.schemas.forecast_schema import (
    CurrentConditionsResponse,
    ForecastRequest,
    ForecastResponse,
    HourlyForecastResponse,
    LocationForecastResponse,
)
from app.services.ml_service import MLServiceClient, MLServiceError
from app.services.waqi_service import fetch_realtime_aqi, get_causal_daily_aqi_from_waqi

logger = logging.getLogger(__name__)

router = APIRouter(prefix="/api/v1/forecast", tags=["Forecasting"])


@router.post("/", response_model=ForecastResponse)
@router.post("", response_model=ForecastResponse, include_in_schema=False)
async def get_forecast(
    request: ForecastRequest,
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    """Generate a Weighted Ensemble AQI forecast from a validated (7 x 11) lookback window."""
    try:
        prediction_response = await ml_service.predict(features=request.features)
        results = prediction_response.get("predictions")
        if not isinstance(results, dict) or not results:
            raise MLServiceError(502, "ML inference service returned an invalid prediction payload.")
        forecasts = {target: data["ensemble_prediction"] for target, data in results.items()}
        components = {target: data["components"] for target, data in results.items()}
        first_target = next(iter(results.values()), {})
        return ForecastResponse(
            forecasts=forecasts,
            components=components,
            weights_used=first_target.get("weights"),
        )
    except MLServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))
    except RuntimeError as re_err:
        raise HTTPException(status_code=503, detail=str(re_err))
    except Exception as exc:
        logger.exception("Error generating ensemble forecast")
        raise HTTPException(status_code=500, detail=f"Error generating forecast: {exc}")


@router.get("/{loc_id}/6h", response_model=HourlyForecastResponse)
async def get_hourly_forecast(
    loc_id: str,
    latitude: Optional[float] = Query(default=None, ge=-90.0, le=90.0),
    longitude: Optional[float] = Query(default=None, ge=-180.0, le=180.0),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    """
    Generate a 6-hour chronological AQI forecast for a city/station using the
    LSTM + XGBoost + SARIMA ensemble anchored to live WAQI observations.
    """
    clean_loc = loc_id.strip()
    if not clean_loc:
        raise HTTPException(status_code=422, detail="Location identifier cannot be empty.")

    try:
        if latitude is not None and longitude is not None:
            waqi_data = await fetch_realtime_aqi(lat=latitude, lon=longitude)
        else:
            waqi_data = await fetch_realtime_aqi(city=clean_loc)
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(status_code=503, detail=f"Unable to fetch live anchor telemetry: {exc}")

    current_aqi = waqi_data.get("aqi")
    if current_aqi is None:
        raise HTTPException(status_code=503, detail="Live AQI reading unavailable for forecasting.")

    causal_hist = [val for _, val in get_causal_daily_aqi_from_waqi(waqi_data)]

    try:
        response = await ml_service.forecast(
            forecast_type="hourly",
            location=waqi_data.get("station") or clean_loc,
            current_aqi=float(current_aqi),
            causal_daily_aqi=causal_hist,
            wind_speed=waqi_data.get("wind_speed"),
            humidity=waqi_data.get("humidity"),
        )
        result = response.get("forecast")
        if not isinstance(result, dict):
            raise MLServiceError(502, "ML inference service returned an invalid hourly forecast.")
        return HourlyForecastResponse(**result)
    except MLServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except ValueError as ve:
        raise HTTPException(status_code=422, detail=str(ve))
    except RuntimeError as re_err:
        raise HTTPException(status_code=503, detail=str(re_err))
    except Exception as exc:
        logger.exception("6h forecast failed for %s", clean_loc)
        raise HTTPException(status_code=500, detail=f"6-hour forecast failed: {exc}")


@router.get("/{loc_id}/current", response_model=CurrentConditionsResponse)
async def get_current_conditions(loc_id: str):
    """Get real-time current air quality conditions for a city/location via WAQI."""
    waqi_data = await fetch_realtime_aqi(city=loc_id)
    return CurrentConditionsResponse(
        location_id=waqi_data.get("station") or loc_id,
        current_aqi=float(waqi_data["aqi"]),
        dominant_pollutant=str(waqi_data.get("dominant_pollutant") or "pm25"),
        category=waqi_data.get("category"),
        pollutants=waqi_data.get("pollutants") or {},
        timestamp=waqi_data.get("timestamp"),
    )


@router.get("/{loc_id}", response_model=LocationForecastResponse)
async def get_location_forecast(
    loc_id: str,
    days_ahead: int = Query(default=7, ge=1, le=14),
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    """Generate multi-day ML ensemble forecast anchored to live WAQI observations."""
    waqi_data = await fetch_realtime_aqi(city=loc_id)
    causal_hist = [val for _, val in get_causal_daily_aqi_from_waqi(waqi_data)]
    try:
        response = await ml_service.forecast(
            forecast_type="multiday",
            location=waqi_data.get("station") or loc_id,
            current_aqi=float(waqi_data["aqi"]),
            causal_daily_aqi=causal_hist,
            days_ahead=days_ahead,
        )
        result = response.get("forecast")
        if not isinstance(result, dict):
            raise MLServiceError(502, "ML inference service returned an invalid multiday forecast.")
        return LocationForecastResponse(**result)
    except MLServiceError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.detail) from exc
    except RuntimeError as re_err:
        raise HTTPException(status_code=503, detail=str(re_err))
    except Exception as exc:
        logger.exception("Multi-day forecast failed for %s", loc_id)
        raise HTTPException(status_code=500, detail=f"Forecast error: {exc}")
