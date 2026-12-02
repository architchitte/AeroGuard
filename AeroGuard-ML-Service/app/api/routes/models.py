import asyncio
from datetime import datetime, timezone
import logging

from fastapi import APIRouter, Depends, HTTPException

from app.api.dependencies import require_service_auth
from app.services.inference import get_model_status, get_recorded_metrics, reload_artifacts

logger = logging.getLogger(__name__)
router = APIRouter(
    prefix="/models",
    dependencies=[Depends(require_service_auth)],
    tags=["Models"],
)


@router.get("")
async def models():
    status = get_model_status(load_if_needed=False)
    return {
        "status": "success",
        "readiness": status,
        "available_models": [
            {"name": name.upper() if name != "xgboost" else "XGBoost", **details}
            for name, details in status["models"].items()
        ],
        "metrics": get_recorded_metrics(),
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.post("/reload")
async def reload_models():
    try:
        status = await asyncio.to_thread(reload_artifacts)
    except Exception as exc:
        logger.exception("ML artifact reload failed")
        raise HTTPException(status_code=500, detail="ML artifact reload failed.") from exc
    return {"status": "success" if status["ready"] else "degraded", "readiness": status}
