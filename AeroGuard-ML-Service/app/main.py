import asyncio
from contextlib import asynccontextmanager
import logging
from datetime import datetime, timezone

from fastapi import FastAPI

from app.api.routes import health, models, predict

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    from app.services.inference import _load_artifacts

    try:
        await asyncio.to_thread(_load_artifacts)
    except Exception:
        logger.exception("ML artifacts failed to load during startup.")
    yield


app = FastAPI(
    title="AeroGuard ML Inference",
    description="Independent model inference service for AeroGuard.",
    version="1.0.0",
    lifespan=lifespan,
)

app.include_router(health.router)
app.include_router(predict.router)
app.include_router(models.router)


@app.get("/")
async def root():
    return {
        "status": "success",
        "service": "AeroGuard ML Inference",
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
