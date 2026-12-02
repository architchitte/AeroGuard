from typing import Optional
from fastapi import APIRouter, HTTPException, Query

from app.schemas.health_schema import HealthRiskResponse
from app.services.health_logic import calculate_health_risk
from app.services.waqi_service import fetch_realtime_aqi

router = APIRouter(prefix="/api/v1/health-risk", tags=["Health Risk Assessment"])


async def _handle_health_risk(
    aqi: Optional[int],
    persona: str,
    location: Optional[str],
    pollutant: str,
) -> HealthRiskResponse:
    resolved_aqi = aqi
    resolved_pollutant = pollutant

    if resolved_aqi is None:
        if not location or not location.strip():
            raise HTTPException(
                status_code=400,
                detail="Either 'aqi' or 'location' query parameter must be provided.",
            )
        live = await fetch_realtime_aqi(city=location.strip())
        resolved_aqi = live.get("aqi")
        if resolved_pollutant == "PM2.5" and live.get("dominant_pollutant"):
            resolved_pollutant = str(live["dominant_pollutant"]).upper()

    if resolved_aqi is None or resolved_aqi < 0 or resolved_aqi > 1000:
        raise HTTPException(status_code=422, detail="AQI must be between 0 and 1000.")

    result = calculate_health_risk(
        aqi=int(resolved_aqi),
        persona=persona,
        pollutant=resolved_pollutant,
    )

    return HealthRiskResponse(
        aqi=int(resolved_aqi),
        risk_category=result["risk_category"],
        risk_level=result["risk_level"],
        color_code=result["color_code"],
        persona=result["persona"],
        primary_pollutant=result["primary_pollutant"],
        description=result["description"],
        cautionary_statement=result["cautionary_statement"],
        health_implications=result["health_implications"],
        at_risk_groups=result["at_risk_groups"],
        actionable_advice=result["actionable_advice"],
        precautions=result["precautions"],
        activity_recommendations=result["activity_recommendations"],
        disclaimer=result["disclaimer"],
    )


@router.get("/", response_model=HealthRiskResponse)
@router.get("", response_model=HealthRiskResponse, include_in_schema=False)
async def get_health_risk(
    aqi: Optional[int] = Query(default=None, ge=0, le=1000, description="Air Quality Index value"),
    persona: str = Query(default="General Public", description="Target persona"),
    location: Optional[str] = Query(default=None, description="Optional city/station name"),
    pollutant: str = Query(default="PM2.5", description="Primary pollutant"),
):
    """Get a persona-specific preventive health risk assessment based on AQI."""
    return await _handle_health_risk(aqi=aqi, persona=persona, location=location, pollutant=pollutant)
