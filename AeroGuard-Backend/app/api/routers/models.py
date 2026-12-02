from typing import List
from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from app.api.dependencies import get_ml_service
from app.services.ml_service import MLServiceClient

router = APIRouter(prefix="/api/v1/models", tags=["Model Management"])


class CompareRequest(BaseModel):
    models: List[str]


@router.post("/load")
async def load_model(ml_service: MLServiceClient = Depends(get_ml_service)):
    """Reload pre-trained ML artifacts and report readiness."""
    result = await ml_service.reload_models()
    status = result.get("readiness", {})
    return {"status": "success" if status["ready"] else "degraded", "details": status}


@router.post("/compare")
async def compare_models(
    request: CompareRequest,
    ml_service: MLServiceClient = Depends(get_ml_service),
):
    """Compare recorded validation performance across requested ensemble models."""
    metrics = (await ml_service.models()).get("metrics", {})
    mae_map = metrics.get("mae_at_fit", {})
    rmse_map = metrics.get("rmse_at_fit", {})

    filtered = {}
    for name in request.models:
        matched = next((k for k in mae_map if k.lower() == name.lower()), None)
        if matched:
            filtered[matched] = {"mae": mae_map[matched], "rmse": rmse_map.get(matched)}

    if not filtered:
        raise HTTPException(status_code=404, detail="None of the requested models have recorded validation metrics.")

    best = min(filtered, key=lambda k: filtered[k]["mae"])
    return {
        "status": "success",
        "best_model": best,
        "metrics": filtered,
        "ensemble_metrics": metrics.get("ensemble_metrics", {}),
    }


@router.get("/quick-compare")
async def quick_compare(ml_service: MLServiceClient = Depends(get_ml_service)):
    """Return recorded validation metrics and ensemble weights."""
    metrics = (await ml_service.models()).get("metrics", {})
    return {"status": "success", "comparison": metrics}


@router.get("/available-models")
async def get_available_models(ml_service: MLServiceClient = Depends(get_ml_service)):
    """Return real runtime readiness and weights of loaded ML ensemble models."""
    status = (await ml_service.models()).get("readiness", {})
    models = status.get("models", {})
    return {
        "status": "success" if status.get("ready") else "degraded",
        "ready": status.get("ready", False),
        "available_models": [
            {"name": "LSTM", **models.get("lstm", {})},
            {"name": "XGBoost", **models.get("xgboost", {})},
            {"name": "SARIMA", **models.get("sarima", {})},
        ],
        "pipeline": status.get("pipeline", {}),
        "errors": status.get("errors", {}),
    }


@router.get("/trained-metrics")
async def get_trained_metrics(ml_service: MLServiceClient = Depends(get_ml_service)):
    """Return recorded validation metrics from ensemble_weights.json."""
    return {"status": "success", "metrics": (await ml_service.models()).get("metrics", {})}
