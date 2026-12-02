from typing import Dict, List


PERSONA_ALIASES: Dict[str, str] = {
    "general public": "General Public",
    "general_public": "General Public",
    "general": "General Public",
    "children / elderly": "Children / Elderly",
    "children": "Children",
    "elderly": "Elderly",
    "vulnerable": "Children / Elderly",
    "outdoor workers / athletes": "Outdoor Workers / Athletes",
    "athletes": "Athletes",
    "athlete": "Athletes",
    "outdoor": "Outdoor Workers / Athletes",
}

MEDICAL_DISCLAIMER = (
    "Informational preventive guidance based on US-EPA AQI standards — "
    "not a medical diagnosis or substitute for professional medical advice."
)


def normalize_persona(persona: str) -> str:
    """Normalize persona labels from UI or API callers into canonical display names."""
    if not persona:
        return "General Public"
    key = " ".join(persona.strip().lower().split())
    return PERSONA_ALIASES.get(key, "General Public")


def _persona_bucket(canonical_persona: str) -> str:
    if canonical_persona in ("Children / Elderly", "Children", "Elderly"):
        return "sensitive"
    if canonical_persona in ("Outdoor Workers / Athletes", "Athletes"):
        return "athletes"
    return "general"


def calculate_health_risk(aqi: int, persona: str = "General Public", pollutant: str = "PM2.5") -> dict:
    """
    Translate raw AQI values into persona-specific preventive health guidance
    based on US-EPA AQI breakpoints.
    """
    canonical_persona = normalize_persona(persona)
    bucket = _persona_bucket(canonical_persona)

    if aqi <= 50:
        category = "Good"
        risk_level = "Low"
        color_code = "#00E400"
        description = "Air quality is satisfactory, and air pollution poses little or no risk."
        cautionary = "Enjoy normal outdoor activities."
        implications = ["Minimal respiratory impact", "Clean ambient air conditions"]
        at_risk = []
        precautions: List[str] = []
        activity = {
            "outdoor": "All outdoor activities appropriate",
            "indoor": "Normal ventilation recommended",
            "exercise": "Normal exercise routine",
        }
        advice = [
            "Air quality is satisfactory and poses little or no environmental risk.",
            "Conditions are suitable for outdoor exercise and routine activities.",
        ]
    elif aqi <= 100:
        category = "Moderate"
        risk_level = "Moderate"
        color_code = "#FFFF00"
        description = (
            "Air quality is acceptable; however, unusually sensitive individuals may experience "
            "minor respiratory irritation during prolonged exertion."
        )
        cautionary = "Unusually sensitive individuals should monitor symptoms during prolonged outdoor exertion."
        implications = ["Acceptable for most individuals", "Mild irritation possible for highly sensitive groups"]
        at_risk = ["Unusually sensitive individuals", "People with asthma"]
        precautions = ["Monitor local AQI updates", "Carry rescue medication if asthmatic"]
        activity = {
            "outdoor": "Acceptable for most people",
            "indoor": "Normal indoor ventilation",
            "exercise": "Normal for most; sensitive individuals pace heavy exertion",
        }
        if bucket == "sensitive":
            advice = [
                "Consider limiting prolonged or intense outdoor exertion if sensitive to air pollution.",
                "Watch for early symptoms such as mild coughing or throat irritation.",
            ]
        elif bucket == "athletes":
            advice = [
                "Consider reducing prolonged high-intensity outdoor training if experiencing coughing or shortness of breath.",
                "Prefer morning or low-traffic routes away from congested roadways.",
            ]
        else:
            advice = [
                "Air quality is acceptable for normal outdoor activities.",
                "Stay aware of changing AQI levels near high-traffic corridors.",
            ]
    elif aqi <= 150:
        category = "Unhealthy for Sensitive Groups"
        risk_level = "Moderate"
        color_code = "#FF7E00"
        description = (
            f"Elevated {pollutant} concentrations may trigger respiratory symptoms in children, "
            "older adults, and people with heart or lung conditions."
        )
        cautionary = "Sensitive groups should reduce prolonged or heavy outdoor exertion."
        implications = [
            "Sensitive groups may experience breathing discomfort",
            "Increased airway irritation during vigorous outdoor activity",
        ]
        at_risk = ["Children", "Elderly", "People with asthma", "People with cardiovascular disease"]
        precautions = [
            "Limit prolonged outdoor exposure for sensitive groups",
            "Keep windows closed near busy roads",
            "Consider a well-fitted N95/KN95 mask outdoors",
        ]
        activity = {
            "outdoor": "Limit prolonged exertion for sensitive groups",
            "indoor": "Move strenuous activities indoors if symptoms occur",
            "exercise": "Reduce intensity and take frequent breaks",
        }
        if bucket == "sensitive":
            advice = [
                "Reduce prolonged or heavy outdoor exertion and take frequent indoor breaks.",
                "Monitor for coughing, wheezing, or shortness of breath.",
                "Use an N95 mask outdoors in high-traffic areas.",
            ]
        elif bucket == "athletes":
            advice = [
                "Shorten outdoor workout duration and lower intensity during peak pollution hours.",
                "Schedule heavy training indoors or during cleaner windows.",
            ]
        else:
            advice = [
                "The general public is less likely to be affected, though prolonged heavy exertion should be paced.",
                "Monitor symptoms if spending extended time outdoors.",
            ]
    elif aqi <= 200:
        category = "Unhealthy"
        risk_level = "High"
        color_code = "#FF0000"
        description = (
            f"High {pollutant} levels mean everyone may begin to experience respiratory effects; "
            "sensitive groups face more pronounced impacts."
        )
        cautionary = "Everyone should reduce prolonged or heavy outdoor exertion."
        implications = [
            "Increased likelihood of airway inflammation and coughing",
            "Elevated cardiovascular and respiratory strain during outdoor exertion",
        ]
        at_risk = ["Everyone", "Children", "Elderly", "Individuals with heart or lung conditions"]
        precautions = [
            "Wear a properly fitted N95/KN95 mask outdoors",
            "Run HEPA indoor air purification if available",
            "Keep doors and windows closed during peak smog",
        ]
        activity = {
            "outdoor": "Reduce outdoor time and avoid heavy exertion",
            "indoor": "Prefer indoor venues with filtered air",
            "exercise": "Move workouts indoors",
        }
        if bucket in ("sensitive", "athletes"):
            advice = [
                "Avoid prolonged or heavy outdoor exertion.",
                "Move physical activities indoors or reschedule until air quality improves.",
                "Wear a well-fitted N95 mask if outdoor travel is unavoidable.",
            ]
        else:
            advice = [
                "Reduce prolonged or heavy outdoor exertion and take regular indoor breaks.",
                "Consider wearing an N95 mask along congested routes.",
            ]
    elif aqi <= 300:
        category = "Very Unhealthy"
        risk_level = "High"
        color_code = "#8F3F97"
        description = "Health alert: risk of respiratory and cardiovascular strain is elevated across the entire population."
        cautionary = "Everyone should avoid prolonged or heavy outdoor exertion."
        implications = [
            "Significant respiratory discomfort likely even for healthy adults",
            "Serious aggravation possible for sensitive groups",
        ]
        at_risk = ["Everyone", "High risk for children, elderly, and asthma patients"]
        precautions = [
            "Avoid outdoor physical activity",
            "Keep windows sealed and run HEPA filtration continuously",
            "Wear an N95/FFP2 respirator for essential outdoor errands",
        ]
        activity = {
            "outdoor": "Avoid outdoor activities",
            "indoor": "Stay indoors with air purification",
            "exercise": "Light indoor mobility only",
        }
        if bucket in ("sensitive", "athletes"):
            advice = [
                "Avoid all physical activity outdoors.",
                "Remain indoors in filtered air and keep exertion low.",
            ]
        else:
            advice = [
                "Avoid prolonged or heavy outdoor exertion and minimize outdoor exposure.",
                "Keep windows closed and use indoor air purification where possible.",
            ]
    else:
        category = "Hazardous"
        risk_level = "Hazardous"
        color_code = "#7E0023"
        description = "Health warning of emergency air pollution conditions affecting the entire population."
        cautionary = "Everyone should avoid all outdoor exertion."
        implications = [
            "Severe respiratory irritation and acute health risk for all populations",
            "Emergency ambient particulate/gas concentrations",
        ]
        at_risk = ["Everyone — emergency conditions"]
        precautions = [
            "Remain indoors with windows and doors sealed",
            "Run HEPA air purifiers continuously",
            "Use a certified N95/FFP2 respirator if stepping outside is unavoidable",
        ]
        activity = {
            "outdoor": "Avoid all outdoor exposure",
            "indoor": "Remain indoors in clean filtered environment",
            "exercise": "Avoid strenuous exertion",
        }
        advice = [
            "Health warning of emergency conditions: avoid all outdoor physical activities.",
            "Remain indoors with windows closed and air filtration active.",
        ]

    return {
        "risk_category": category,
        "risk_level": risk_level,
        "color_code": color_code,
        "persona": canonical_persona,
        "primary_pollutant": pollutant,
        "description": description,
        "cautionary_statement": cautionary,
        "health_implications": implications,
        "at_risk_groups": at_risk,
        "actionable_advice": advice,
        "precautions": precautions,
        "activity_recommendations": activity,
        "disclaimer": MEDICAL_DISCLAIMER,
    }
