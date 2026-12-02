import secrets
from typing import Optional

from fastapi import Header, HTTPException, status

from app.core.config import settings


async def require_service_auth(authorization: Optional[str] = Header(default=None)) -> None:
    expected_key = settings.ML_SERVICE_API_KEY
    if not expected_key:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="ML service authentication is not configured.",
        )

    scheme, separator, supplied_key = (authorization or "").partition(" ")
    if (
        not separator
        or scheme.lower() != "bearer"
        or not secrets.compare_digest(supplied_key, expected_key)
    ):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="A valid bearer token is required.",
            headers={"WWW-Authenticate": "Bearer"},
        )
