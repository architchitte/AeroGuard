import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.main import app


def test_authenticated_prediction_matches_existing_ensemble(monkeypatch):
    monkeypatch.setattr(settings, "ML_SERVICE_API_KEY", "test-token")
    features = [
        [80 + i, 82 + i, 85 + i, 83 + i, 2.1, 84 + i, 3.2, 0.0, 1.0, 0.5, 0.866]
        for i in range(7)
    ]

    with TestClient(app) as client:
        readiness = client.get("/health/ready")
        assert readiness.status_code == 200
        assert readiness.json()["ready"] is True

        unauthorized = client.post("/predict", json={"features": features})
        assert unauthorized.status_code == 401

        response = client.post(
            "/predict",
            headers={"Authorization": "Bearer test-token"},
            json={"features": features},
        )
        headers = {"Authorization": "Bearer test-token"}
        model_status = client.get("/models", headers=headers)
        hourly = client.post(
            "/predict/forecast",
            headers=headers,
            json={
                "forecast_type": "hourly",
                "location": "Test City",
                "current_aqi": 90,
                "causal_daily_aqi": list(range(75, 96)),
                "wind_speed": 2,
                "humidity": 70,
            },
        )
        multiday = client.post(
            "/predict/forecast",
            headers=headers,
            json={
                "forecast_type": "multiday",
                "location": "Test City",
                "current_aqi": 90,
                "causal_daily_aqi": list(range(75, 96)),
                "days_ahead": 3,
            },
        )
        xai = client.post(
            "/predict/xai",
            headers=headers,
            json={
                "city": "Test City",
                "current_aqi": 90,
                "causal_daily_aqi": list(range(75, 96)),
                "pollutants": {"pm25": 35.5, "pm10": 50},
            },
        )
        history = client.get("/predict/historical-series?days=30", headers=headers)

    assert response.status_code == 200
    result = response.json()
    assert result["status"] == "success"
    prediction = result["predictions"]["AQI"]
    assert prediction["components"]["lstm"] == pytest.approx(84.76, abs=0.02)
    assert prediction["components"]["xgboost"] == pytest.approx(126.21, abs=0.02)
    assert prediction["components"]["sarima"] == pytest.approx(89.47, abs=0.02)
    assert prediction["ensemble_prediction"] == pytest.approx(101.25, abs=0.02)
    assert model_status.status_code == 200
    assert model_status.json()["readiness"]["ready"] is True
    assert hourly.status_code == 200
    assert len(hourly.json()["forecast"]["forecast"]) == 6
    assert multiday.status_code == 200
    assert len(multiday.json()["forecast"]["forecast"]) == 3
    assert xai.status_code == 200
    assert "TreeSHAP" in xai.json()["prediction"]["method"]
    assert history.status_code == 200
    assert len(history.json()["series"]) == 30
