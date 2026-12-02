from enum import Enum
from typing import Dict, List, Optional
from pydantic import BaseModel, Field


class PersonaEnum(str, Enum):
    CHILDREN_ELDERLY = "Children / Elderly"
    CHILDREN = "Children"
    ELDERLY = "Elderly"
    OUTDOOR_WORKERS_ATHLETES = "Outdoor Workers / Athletes"
    ATHLETES = "Athletes"
    GENERAL_PUBLIC = "General Public"


class HealthRiskRequest(BaseModel):
    aqi: Optional[int] = Field(default=None, ge=0, le=1000, description="The Air Quality Index value")
    persona: str = Field(default="General Public", description="The target persona for health advice")
    location: Optional[str] = Field(default=None, description="Optional city/station name")
    pollutant: str = Field(default="PM2.5", description="Primary pollutant")


class HealthRiskResponse(BaseModel):
    aqi: int
    risk_category: str
    risk_level: str
    color_code: str
    persona: str
    primary_pollutant: str
    description: str
    cautionary_statement: str
    health_implications: List[str]
    at_risk_groups: List[str]
    actionable_advice: List[str]
    precautions: List[str]
    activity_recommendations: Dict[str, str]
    disclaimer: str
    model_source: str = "AeroGuard EPA Rules Engine"
