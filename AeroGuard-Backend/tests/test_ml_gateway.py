from fastapi.testclient import TestClient

from app.api.dependencies import get_ml_service
from app.main import app


class FakeMLService:
    async def predict(self, features):
        assert len(features) == 7
        return {
            "status": "success",
            "predictions": {
                "AQI": {
                    "ensemble_prediction": 101.25,
                    "components": {"lstm": 84.76, "xgboost": 126.21, "sarima": 89.47},
                    "weights": {"lstm": 0.2896, "xgboost": 0.3577, "sarima": 0.3528},
                }
            },
        }


def test_backend_liveness_does_not_depend_on_ml_service():
    with TestClient(app) as client:
        response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "healthy"


def test_forecast_api_preserves_existing_response_contract():
    fake_service = FakeMLService()
    app.dependency_overrides[get_ml_service] = lambda: fake_service
    features = [
        [80 + i, 82 + i, 85 + i, 83 + i, 2.1, 84 + i, 3.2, 0.0, 1.0, 0.5, 0.866]
        for i in range(7)
    ]

    try:
        with TestClient(app) as client:
            response = client.post("/api/v1/forecast/", json={"features": features})
    finally:
        app.dependency_overrides.pop(get_ml_service, None)

    assert response.status_code == 200
    body = response.json()
    assert body["forecasts"] == {"AQI": 101.25}
    assert body["components"]["AQI"]["lstm"] == 84.76
    assert body["weights_used"]["xgboost"] == 0.3577
