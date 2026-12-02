from contextlib import asynccontextmanager
from datetime import datetime, timezone

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings, setup_logging
from app.services.ml_service import MLServiceClient, MLServiceError

setup_logging()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Create one reusable asynchronous client for the independent ML service."""
    ml_service = MLServiceClient(settings)
    await ml_service.start()
    app.state.ml_service = ml_service
    try:
        yield
    finally:
        await ml_service.close()


app = FastAPI(
    title="AeroGuard API",
    description="Hyper-Local Air Quality & Health Risk Forecaster",
    version="2.0.0",
    lifespan=lifespan,
)


@app.exception_handler(MLServiceError)
async def handle_ml_service_error(_request, exc: MLServiceError):
    return JSONResponse(status_code=exc.status_code, content={"detail": exc.detail})


# Configure CORS cleanly per Fetch/CORS spec (disallow credentials if wildcard '*' is set)
cors_origins = settings.CORS_ORIGINS or ["http://localhost:5173"]
allow_creds = "*" not in cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=allow_creds,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["Health"])
async def root_health_check():
    return {
        "status": "success",
        "message": "AeroGuard API is running",
        "version": "2.0.0",
    }


@app.get("/health", tags=["Health"])
@app.get("/api/v1/health", tags=["Health"])
async def api_health_check():
    return {
        "status": "healthy",
        "service": "AeroGuard API",
        "version": "2.0.0",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "waqi_configured": bool(settings.waqi_api_key),
        "groq_configured": bool(settings.groq_api_key),
        "ml_ready": None,
        "ml_service_configured": bool(settings.ML_SERVICE_URL and settings.ML_SERVICE_API_KEY),
    }


@app.get("/health/ready", tags=["Health"])
async def application_readiness():
    ml_service: MLServiceClient = app.state.ml_service
    try:
        ml_status = await ml_service.readiness()
    except MLServiceError as exc:
        return JSONResponse(
            status_code=503,
            content={
                "status": "not_ready",
                "service": "AeroGuard API",
                "ml_ready": False,
                "detail": exc.detail,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            },
        )
    ready = bool(ml_status.get("ready"))
    return JSONResponse(
        status_code=200 if ready else 503,
        content={
            "status": "ready" if ready else "not_ready",
            "service": "AeroGuard API",
            "ml_ready": ready,
            "ml_service": ml_status,
            "timestamp": datetime.now(timezone.utc).isoformat(),
        },
    )


# Register Routers
from app.api.routers import ai, analytics, forecast, health_risk, historical, models, realtime

app.include_router(ai.router)
app.include_router(health_risk.router)
app.include_router(forecast.router)
app.include_router(realtime.router)
app.include_router(models.router)
app.include_router(historical.router)
app.include_router(historical.analysis_router)
app.include_router(analytics.router)

if __name__ == "__main__":
    import uvicorn

    uvicorn.run("app.main:app", host="0.0.0.0", port=8000, reload=settings.DEBUG)
