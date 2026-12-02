from pydantic import BaseModel
from typing import Any, Dict, List, Optional, Union


class PollutantValue(BaseModel):
    v: Optional[float] = None


class IaqiNode(BaseModel):
    pm25: Optional[PollutantValue] = None
    pm10: Optional[PollutantValue] = None
    no2: Optional[PollutantValue] = None
    o3: Optional[PollutantValue] = None
    so2: Optional[PollutantValue] = None
    co: Optional[PollutantValue] = None
    t: Optional[PollutantValue] = None
    h: Optional[PollutantValue] = None
    w: Optional[PollutantValue] = None
    p: Optional[PollutantValue] = None
    dew: Optional[PollutantValue] = None


class CityNode(BaseModel):
    name: str
    geo: List[float] = []
    url: Optional[str] = None


class ForecastDay(BaseModel):
    avg: float
    day: str
    max: float
    min: float


class DailyForecast(BaseModel):
    pm25: Optional[List[ForecastDay]] = None
    pm10: Optional[List[ForecastDay]] = None
    o3: Optional[List[ForecastDay]] = None
    uvi: Optional[List[ForecastDay]] = None


class ForecastNode(BaseModel):
    daily: Optional[DailyForecast] = None


class WaqiDataNode(BaseModel):
    aqi: Optional[Union[int, float, str]] = None
    idx: Optional[int] = None
    city: Optional[CityNode] = None
    dominentpol: Optional[str] = None
    iaqi: Optional[IaqiNode] = None
    forecast: Optional[ForecastNode] = None


class WaqiResponse(BaseModel):
    status: str
    data: Optional[Union[WaqiDataNode, Any]] = None
