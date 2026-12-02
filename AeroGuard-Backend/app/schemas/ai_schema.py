from pydantic import BaseModel, Field
from typing import Dict, List, Optional


class HealthAdvisorySchema(BaseModel):
    message: str
    severity: str
    affected_groups: List[str] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)


class BriefingResponse(BaseModel):
    city: str
    persona: str
    aqi: Optional[int] = None
    category: str = "Unknown"
    dominant_pollutant: Optional[str] = None
    briefing: str
    advice: str
    explanation: str
    health_advisory: HealthAdvisorySchema
    grounded_pollutants: Dict[str, float] = Field(default_factory=dict)
    provider: str = "fallback"
    model: str = "deterministic-fallback"
    disclaimer: str = "Preventive environmental guidance only, not medical advice."


class ExplainForecastRequest(BaseModel):
    aqi_value: int = Field(..., ge=0, le=1000, description="The forecasted AQI value")
    trend: str = Field(..., min_length=1, max_length=64, description="Trend of the AQI, e.g., 'rising', 'falling', 'stable'")
    factors: List[str] = Field(..., min_length=1, description="List of factors affecting the AQI")
    city: Optional[str] = Field(default=None, description="Optional city context")
    persona: Optional[str] = Field(default="general_public", description="Optional target persona")


class ExplainForecastResponse(BaseModel):
    explanation: str
    provider: str = "fallback"
    model: str = "deterministic-fallback"
