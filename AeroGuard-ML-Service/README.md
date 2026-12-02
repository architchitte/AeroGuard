---
title: AeroGuard ML Inference
emoji: 🌫️
colorFrom: gray
colorTo: red
sdk: docker
app_port: 7860
---

# AeroGuard ML Inference Service

This Hugging Face Docker Space hosts the existing AeroGuard ensemble inference pipeline. Model artifacts are stored unchanged in `app/models/`; the service loads them once when the application starts.

## Local run

```powershell
cd AeroGuard-ML-Service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Replace ML_SERVICE_API_KEY with a generated secret.
python run.py
```

The service also reads `PORT` and `MODEL_DIR` from the environment. The Docker image uses port `7860`.

## API

- `GET /health` — process liveness.
- `GET /health/ready` — model and service readiness.
- `GET /models` — model status and recorded training metrics; requires bearer authentication.
- `POST /predict` — validated ensemble inference on the trained 7 × 11 feature matrix.
- `POST /predict/forecast` — hourly or multiday forecast using the existing pipeline.
- `POST /predict/xai` — existing XGBoost TreeSHAP and measured pollutant explanation.
- `GET /predict/historical-series?days=90` — embedded SARIMA training history used by historical analysis.

Prediction and model-management requests require `Authorization: Bearer <ML_SERVICE_API_KEY>`. Set that secret in the Space's Secrets and use the exact same secret as `ML_SERVICE_API_KEY` in Render. Do not put it in Vercel variables.

## Hugging Face deployment

1. Create a Hugging Face Space and select **Docker**.
2. Install Git LFS, then push this directory as the Space repository root (including the `app/models/` artifacts). The `.gitattributes` file stores the SARIMA pickle through LFS.
3. Add a Space Secret named `ML_SERVICE_API_KEY` with a strong random value.
4. Wait for the Space to build and start, then verify `https://<space-name>.hf.space/health` and `/health/ready`.
5. Configure Render's `ML_SERVICE_URL` to the Space URL and `ML_SERVICE_API_KEY` to the same secret.

The free CPU Space may sleep while idle. The first prediction can take several minutes while the container starts and loads TensorFlow, XGBoost, and SARIMA artifacts.

## Render native deployment (if used instead of the Docker Space)

Set Render's **Root Directory** to `AeroGuard-ML-Service` and use Python 3.11.9. The `.python-version` file pins this runtime; Python 3.14 is incompatible with the pinned NumPy, pandas, and TensorFlow dependencies. Use `pip install -r requirements.txt` as the build command and `python run.py` as the start command, with `MODEL_DIR=app/models` and `PORT` set to Render's provided port.
