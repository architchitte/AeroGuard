from fastapi import Request

from app.services.ml_service import MLServiceClient


def get_ml_service(request: Request) -> MLServiceClient:
    return request.app.state.ml_service