from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import require_service_auth
from app.schemas.prediction import ExplainabilityRequest, ForecastRequest, PredictionRequest
from app.services import inference

logger = logging.getLogger(__name__)
router = APIRouter(
    dependencies=[Depends(require_service_auth)],
    tags=["Inference"],
)


def _prediction_metadata():
    return {
        "model_info": inference.get_model_status(load_if_needed=False),
        "prediction_timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/predict")
async def predict(request: PredictionRequest):
    try:
        predictions = await inference.generate_ensemble_forecast(request.features)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("Ensemble inference failed")
        raise HTTPException(status_code=500, detail="Ensemble inference failed.") from exc

    return {"status": "success", "predictions": predictions, **_prediction_metadata()}


@router.post("/predict/forecast")
async def predict_forecast(request: ForecastRequest):
    try:
        if request.forecast_type == "hourly":
            result = await inference.generate_6h_forecast(
                location=request.location,
                current_aqi=request.current_aqi,
                causal_daily_aqi=request.causal_daily_aqi,
                wind_speed=request.wind_speed,
                humidity=request.humidity,
            )
        else:
            result = await inference.generate_multiday_forecast(
                location=request.location,
                current_aqi=request.current_aqi,
                causal_daily_aqi=request.causal_daily_aqi,
                days_ahead=request.days_ahead,
            )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("%s forecast inference failed", request.forecast_type)
        raise HTTPException(status_code=500, detail="Forecast inference failed.") from exc

    return {"status": "success", "forecast": result, **_prediction_metadata()}


@router.post("/predict/xai")
async def predict_xai(request: ExplainabilityRequest):
    try:
        result = await inference.compute_xai_explanation(
            city=request.city,
            current_aqi=request.current_aqi,
            causal_daily_aqi=request.causal_daily_aqi,
            pollutants=request.pollutants,
        )
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except RuntimeError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    except Exception as exc:
        logger.exception("XAI inference failed")
        raise HTTPException(status_code=500, detail="XAI inference failed.") from exc

    return {"status": "success", "prediction": result, **_prediction_metadata()}


@router.get("/predict/historical-series")
async def historical_series(days: int = 90):
    if days < 1 or days > 90:
        raise HTTPException(status_code=422, detail="days must be between 1 and 90.")

    series = inference.get_embedded_historical_series()
    data = []
    if series is not None:
        data = [
            {"date": index.strftime("%Y-%m-%d"), "aqi": round(float(value), 1)}
            for index, value in series.iloc[-days:].items()
        ]
    return {"status": "success", "series": data, **_prediction_metadata()}
