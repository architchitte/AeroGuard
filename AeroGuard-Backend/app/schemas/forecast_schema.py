from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class ForecastRequest(BaseModel):
    features: List[List[float]] = Field(
        ...,
        description="A 2D list of floats representing the (7 x 11) historical lookback window data.",
    )


class ForecastResponse(BaseModel):
    forecasts: Dict[str, float] = Field(
        ...,
        description="Predicted values for each target.",
    )
    model_type: str = "Weighted Ensemble"
    components: Dict[str, Dict[str, Any]] = Field(
        ...,
        description="Individual predictions from SARIMA, XGBoost, and LSTM for each target.",
    )
    weights_used: Optional[Dict[str, float]] = None
    model_config = {"protected_namespaces": ()}


class LocationForecastResponse(BaseModel):
    location_id: str
    forecast_days: int
    data: Dict[str, Any]
    forecast: List[Dict[str, Any]] = Field(default_factory=list)
    model_type: str = "Weighted Ensemble"
    model_config = {"protected_namespaces": ()}


class CurrentConditionsResponse(BaseModel):
    location_id: str
    current_aqi: float
    dominant_pollutant: str
    category: Optional[str] = None
    pollutants: Dict[str, Optional[float]] = Field(default_factory=dict)
    timestamp: Optional[str] = None


class HourlyForecastResponse(BaseModel):
    location_id: str
    current_aqi: Optional[float] = None
    forecast: List[Dict[str, Any]]
    summary: Optional[Dict[str, Any]] = None
    components: Optional[Dict[str, Any]] = None
    model_type: str = "hybrid_ensemble"
    model_metadata: Optional[Dict[str, Any]] = None
    generated_at: Optional[str] = None
    model_config = {"protected_namespaces": ()}
