import asyncio
import json
import logging
import re
from typing import Any, Dict, List, Optional

import groq
from groq import AsyncGroq

from app.core.config import settings
from app.schemas.ai_schema import ExplainForecastRequest
from app.services.health_logic import (
    MEDICAL_DISCLAIMER,
    calculate_health_risk,
    normalize_persona,
)
from app.services.waqi_service import fetch_realtime_aqi

logger = logging.getLogger(__name__)

# Valid severity labels expected by the frontend UI
VALID_SEVERITIES = {"info", "warning", "alert"}


def _severity_from_aqi(aqi: Optional[int]) -> str:
    if aqi is None:
        return "warning"
    if aqi <= 100:
        return "info"
    if aqi <= 150:
        return "warning"
    return "alert"


def _clean_json_text(raw: str) -> str:
    text = raw.strip()
    if text.startswith("```"):
        text = re.sub(r"^```(?:json)?\s*", "", text)
        text = re.sub(r"\s*```$", "", text)
    return text.strip()


def _create_groq_client(api_key: str) -> AsyncGroq:
    return AsyncGroq(
        api_key=api_key,
        timeout=settings.GROQ_TIMEOUT_SECONDS,
        max_retries=0,  # Explicit bounded retry loop below handles transient vs auth errors cleanly
    )


async def _call_groq_chat(
    messages: List[Dict[str, str]],
    temperature: float = 0.4,
    max_tokens: int = 350,
    json_mode: bool = False,
) -> Optional[str]:
    """
    Execute a chat completion request against Groq with bounded retries,
    timeout handling, rate-limit backoff, and safe failure isolation.
    Never exposes or logs API keys.
    """
    api_key = settings.groq_api_key
    if not api_key:
        logger.info("GROQ_API_KEY is not configured; using deterministic fallback response.")
        return None

    model_name = (settings.GROQ_MODEL or "llama-3.3-70b-versatile").strip()
    max_retries = max(0, settings.GROQ_MAX_RETRIES)

    kwargs: Dict[str, Any] = {
        "model": model_name,
        "messages": messages,
        "temperature": temperature,
        "max_tokens": max_tokens,
    }
    if json_mode:
        kwargs["response_format"] = {"type": "json_object"}

    client = _create_groq_client(api_key)
    try:
        for attempt in range(max_retries + 1):
            try:
                completion = await client.chat.completions.create(**kwargs)
                choices = getattr(completion, "choices", None) or []
                if not choices:
                    logger.warning("Groq returned empty choices.")
                    return None
                content = getattr(choices[0].message, "content", None)
                if not isinstance(content, str) or not content.strip():
                    logger.warning("Groq returned empty message content.")
                    return None
                return content.strip()

            except groq.AuthenticationError:
                logger.error("Groq authentication failed (invalid GROQ_API_KEY). Falling back deterministically.")
                return None
            except (groq.BadRequestError, groq.NotFoundError, groq.PermissionDeniedError) as exc:
                logger.error(
                    "Groq rejected request (%s, model=%s). Falling back deterministically.",
                    type(exc).__name__,
                    model_name,
                )
                return None
            except (groq.RateLimitError, groq.APITimeoutError, groq.APIConnectionError, groq.InternalServerError) as exc:
                logger.warning(
                    "Groq transient error (attempt %d/%d): %s",
                    attempt + 1,
                    max_retries + 1,
                    type(exc).__name__,
                )
                if attempt < max_retries:
                    await asyncio.sleep(0.5 * (2 ** attempt))
                    continue
                return None
            except groq.APIStatusError as exc:
                status_code = getattr(exc, "status_code", 0)
                if status_code in (429, 500, 502, 503, 504) and attempt < max_retries:
                    logger.warning(
                        "Groq status %s (attempt %d/%d); retrying...",
                        status_code,
                        attempt + 1,
                        max_retries + 1,
                    )
                    await asyncio.sleep(0.5 * (2 ** attempt))
                    continue
                logger.error("Groq APIStatusError (%s). Falling back deterministically.", status_code)
                return None
            except Exception as exc:
                logger.error("Unexpected Groq client error: %s", type(exc).__name__)
                return None
    finally:
        await client.close()

    return None


def _build_deterministic_briefing(
    city: str,
    persona: str,
    aqi: Optional[int],
    dominant: str,
    pollutants: Dict[str, float],
    forecast_summary: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """Generate a grounded, non-hallucinated deterministic briefing when Groq is unavailable."""
    canonical_persona = normalize_persona(persona)

    if aqi is None:
        explanation = (
            f"Live air quality telemetry for {city} is currently unavailable from WAQI. "
            f"No pollutant readings have been estimated; please verify station connectivity or try another nearby Indian city."
        )
        advice = "Check local station availability before strenuous outdoor activity."
        return {
            "city": city,
            "persona": canonical_persona,
            "aqi": None,
            "category": "Unknown",
            "dominant_pollutant": None,
            "briefing": explanation,
            "advice": advice,
            "explanation": explanation,
            "health_advisory": {
                "message": advice,
                "severity": "warning",
                "affected_groups": ["Sensitive Groups"],
                "recommended_actions": [
                    "Verify live station readings before outdoor exertion",
                    "Prefer indoor ventilation if visible haze is present",
                    "Consult local advisories for real-time updates",
                ],
            },
            "grounded_pollutants": {},
            "provider": "fallback",
            "model": "deterministic-fallback",
            "disclaimer": MEDICAL_DISCLAIMER,
        }

    risk = calculate_health_risk(aqi=aqi, persona=canonical_persona, pollutant=dominant.upper())
    category = risk["risk_category"]
    measured_parts = [f"{k.upper()}: {v}" for k, v in pollutants.items()]
    pollutant_summary = ", ".join(measured_parts[:4]) if measured_parts else f"dominant pollutant {dominant.upper()}"

    trend_text = ""
    if forecast_summary and forecast_summary.get("trend"):
        avg_fc = forecast_summary.get("average_aqi")
        trend_text = (
            f" The 6-hour ML trajectory indicates a {forecast_summary['trend']} trend"
            + (f" averaging around {avg_fc} AQI." if avg_fc is not None else ".")
        )

    explanation = (
        f"{city} currently records an AQI of {aqi} ({category}), driven primarily by "
        f"{dominant.upper()} ({pollutant_summary}).{trend_text} {risk['description']}"
    )
    advice = " ".join(risk["actionable_advice"][:2])
    actions = (risk["actionable_advice"] + risk["precautions"])[:3]

    return {
        "city": city,
        "persona": canonical_persona,
        "aqi": aqi,
        "category": category,
        "dominant_pollutant": dominant,
        "briefing": explanation,
        "advice": advice,
        "explanation": explanation,
        "health_advisory": {
            "message": risk["cautionary_statement"],
            "severity": _severity_from_aqi(aqi),
            "affected_groups": risk["at_risk_groups"],
            "recommended_actions": actions,
        },
        "grounded_pollutants": pollutants,
        "provider": "fallback",
        "model": "deterministic-fallback",
        "disclaimer": MEDICAL_DISCLAIMER,
    }


def _validate_briefing_json(raw_content: str, fallback: Dict[str, Any]) -> Optional[Dict[str, Any]]:
    """Parse and validate Groq JSON response so malformed output never reaches the UI."""
    try:
        parsed = json.loads(_clean_json_text(raw_content))
    except json.JSONDecodeError:
        return None

    if not isinstance(parsed, dict):
        return None

    explanation = parsed.get("explanation")
    advice = parsed.get("advice")
    severity = parsed.get("severity")
    actions = parsed.get("recommended_actions")

    if not isinstance(explanation, str) or len(explanation.strip()) < 15:
        return None
    if not isinstance(advice, str) or len(advice.strip()) < 10:
        advice = fallback["advice"]
    if not isinstance(severity, str) or severity.strip().lower() not in VALID_SEVERITIES:
        severity = fallback["health_advisory"]["severity"]
    else:
        severity = severity.strip().lower()

    if isinstance(actions, list):
        clean_actions = [str(a).strip() for a in actions if isinstance(a, str) and a.strip()][:3]
    else:
        clean_actions = []
    if not clean_actions:
        clean_actions = fallback["health_advisory"]["recommended_actions"]

    return {
        **fallback,
        "briefing": explanation.strip(),
        "advice": advice.strip(),
        "explanation": explanation.strip(),
        "health_advisory": {
            "message": advice.strip(),
            "severity": severity,
            "affected_groups": fallback["health_advisory"]["affected_groups"],
            "recommended_actions": clean_actions,
        },
        "provider": "groq",
        "model": (settings.GROQ_MODEL or "llama-3.3-70b-versatile").strip(),
    }


async def generate_health_briefing(
    city: str,
    persona: str,
    forecast_summary: Optional[Dict[str, Any]] = None,
) -> Dict[str, Any]:
    """
    Generate a grounded environmental health briefing using Groq LLM backed by live WAQI
    telemetry and ML forecast summary, with deterministic fallback when Groq is unavailable.
    """
    canonical_persona = normalize_persona(persona)

    # 1. Ground strictly in live WAQI observations
    aqi: Optional[int] = None
    dominant = "pm25"
    measured_pollutants: Dict[str, float] = {}
    station_name = city

    try:
        waqi_data = await fetch_realtime_aqi(city=city)
        aqi = waqi_data.get("aqi")
        dominant = waqi_data.get("dominant_pollutant") or waqi_data.get("dominentpol") or "pm25"
        station_name = waqi_data.get("station") or city
        measured_pollutants = {
            k: round(float(v), 2)
            for k, v in (waqi_data.get("pollutants") or {}).items()
            if v is not None
        }
    except Exception as exc:
        logger.warning("WAQI lookup failed during AI briefing for %s: %s", city, exc)

    fallback = _build_deterministic_briefing(
        city=station_name,
        persona=canonical_persona,
        aqi=aqi,
        dominant=dominant,
        pollutants=measured_pollutants,
        forecast_summary=forecast_summary,
    )

    # Do not call LLM to speculate if no real-time measurements are available
    if aqi is None:
        return fallback

    system_prompt = (
        "You are an environmental air quality intelligence advisor. "
        "Explain ONLY the exact AQI, pollutant measurements, and forecast context provided by the user. "
        "STRICT RULES:\n"
        "1. NEVER invent, estimate, or alter pollutant numbers, forecast values, or statistics.\n"
        "2. Provide preventive environmental health guidance only — NEVER diagnose or prescribe medicine.\n"
        "3. Respond ONLY with a valid JSON object matching this exact schema:\n"
        '{"explanation": "2-3 concise human-readable sentences referencing the actual AQI and pollutants.", '
        '"advice": "1-2 sentences of persona-tailored preventive guidance.", '
        '"severity": "info | warning | alert", '
        '"recommended_actions": ["short action 1", "short action 2", "short action 3"]}'
    )

    context_payload = {
        "city": station_name,
        "persona": canonical_persona,
        "current_aqi": aqi,
        "aqi_category": fallback["category"],
        "dominant_pollutant": dominant.upper(),
        "measured_pollutants": measured_pollutants,
        "forecast_6h_summary": forecast_summary or "Not provided",
    }

    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": f"Verified telemetry:\n{json.dumps(context_payload)}"},
    ]

    raw_response = await _call_groq_chat(messages=messages, temperature=0.35, max_tokens=320, json_mode=True)
    if not raw_response:
        return fallback

    validated = _validate_briefing_json(raw_response, fallback)
    if validated is None:
        logger.warning("Groq briefing response failed validation; returning deterministic fallback.")
        return fallback

    return validated


async def explain_forecast(request: ExplainForecastRequest) -> Dict[str, str]:
    """
    Generate a grounded natural-language explanation of an AQI forecast using Groq,
    falling back deterministically if Groq is unavailable or returns invalid output.
    """
    factors_clean = [f.strip() for f in request.factors if isinstance(f, str) and f.strip()]
    factors_str = ", ".join(factors_clean) if factors_clean else "recent AQI persistence"
    canonical_persona = normalize_persona(request.persona or "General Public")
    risk = calculate_health_risk(aqi=request.aqi_value, persona=canonical_persona)

    city_prefix = f"For {request.city}, the " if request.city else "The "
    fallback_text = (
        f"{city_prefix}forecasted AQI of {request.aqi_value} ({risk['risk_category']}) shows a "
        f"{request.trend} trajectory driven primarily by {factors_str}. "
        f"{risk['cautionary_statement']}"
    )

    system_prompt = (
        "You are an atmospheric data scientist explaining a machine learning AQI forecast. "
        "Explain the provided AQI value, trend, and model factors in 2-3 clear sentences for the public. "
        "STRICT RULES: Reference ONLY the provided numbers and factors; do NOT invent pollutant values "
        "or medical diagnoses; output plain prose with no markdown code blocks."
    )

    user_prompt = (
        f"City: {request.city or 'Target Station'}\n"
        f"Persona: {canonical_persona}\n"
        f"Forecasted AQI: {request.aqi_value} ({risk['risk_category']})\n"
        f"Trend: {request.trend}\n"
        f"Key Drivers: {factors_str}"
    )

    raw_response = await _call_groq_chat(
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.3,
        max_tokens=220,
        json_mode=False,
    )

    if not raw_response:
        return {"explanation": fallback_text, "provider": "fallback", "model": "deterministic-fallback"}

    cleaned = _clean_json_text(raw_response)
    if len(cleaned) < 15:
        return {"explanation": fallback_text, "provider": "fallback", "model": "deterministic-fallback"}

    return {
        "explanation": cleaned,
        "provider": "groq",
        "model": (settings.GROQ_MODEL or "llama-3.3-70b-versatile").strip(),
    }
