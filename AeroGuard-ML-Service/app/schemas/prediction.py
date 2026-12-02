from typing import Dict, List, Literal, Optional

from pydantic import BaseModel, Field


class PredictionRequest(BaseModel):
    features: List[List[float]] = Field(
        ...,
        description="Ordered (7 x 11) feature window required by the trained ensemble.",
    )


class ForecastRequest(BaseModel):
    forecast_type: Literal["hourly", "multiday"]
    location: str = Field(..., min_length=1, max_length=200)
    current_aqi: float = Field(..., ge=0, le=1000)
    causal_daily_aqi: Optional[List[Optional[float]]] = None
    wind_speed: Optional[float] = Field(default=None, ge=0)
    humidity: Optional[float] = Field(default=None, ge=0, le=100)
    days_ahead: int = Field(default=7, ge=1, le=14)


class ExplainabilityRequest(BaseModel):
    city: str = Field(..., min_length=1, max_length=100)
    current_aqi: float = Field(..., ge=0, le=1000)
    causal_daily_aqi: Optional[List[Optional[float]]] = None
    pollutants: Optional[Dict[str, Optional[float]]] = None
