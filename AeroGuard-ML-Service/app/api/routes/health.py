from datetime import datetime, timezone
import logging

from fastapi import APIRouter
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.services.inference import get_model_status

logger = logging.getLogger(__name__)
router = APIRouter(tags=["Health"])


@router.get("/health")
async def health():
    return {
        "status": "healthy",
        "service": "AeroGuard ML Inference",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }


@router.get("/health/ready")
async def readiness():
    model_status = get_model_status(load_if_needed=False)
    auth_configured = bool(settings.ML_SERVICE_API_KEY)
    ready = bool(model_status["ready"] and auth_configured)
    if not auth_configured:
        logger.error("ML_SERVICE_API_KEY is not configured; inference endpoints are disabled.")

    payload = {
        "status": "ready" if ready else "not_ready",
        "ready": ready,
        "model_ready": model_status["ready"],
        "auth_configured": auth_configured,
        "models": model_status["models"],
        "scalers": model_status["scalers"],
        "pipeline": model_status["pipeline"],
        "errors": model_status["errors"],
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
    return JSONResponse(content=payload, status_code=200 if ready else 503)
