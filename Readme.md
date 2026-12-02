# AeroGuard

AeroGuard is an air-quality intelligence platform with real-time AQI data, historical analytics, ensemble forecasts, explainable AI, and personalized health guidance.

## Production architecture

```text
Browser
  React + Vite on Vercel
       │ HTTPS (VITE_API_BASE_URL)
       ▼
  FastAPI application on Render
       │ HTTPS + Bearer token (ML_SERVICE_URL)
       ▼
  FastAPI inference service on Hugging Face Spaces (Docker, port 7860)
       ├── TensorFlow/Keras LSTM
       ├── XGBoost
       ├── SARIMA
       └── Scalers and existing feature preprocessing
```

The Render backend remains the only API used by the browser. It owns WAQI/Groq integrations, data collection, health logic, and the existing public API routes. The Hugging Face service owns all model artifacts, preprocessing, model loading, forecasts, and XGBoost TreeSHAP. The model artifacts and prediction algorithms have been moved without retraining or modifying their contents.

### Project structure

```text
AeroGuard-Deploy/
├── AeroGuard-Backend/
│   ├── app/
│   │   ├── api/
│   │   │   ├── routers/             # Existing public FastAPI routes
│   │   │   └── dependencies.py
│   │   ├── core/config.py
│   │   ├── schemas/                 # Existing public request/response schemas
│   │   ├── services/
│   │   │   ├── ml_service.py        # Async HTTP client to the ML service
│   │   │   ├── data_pipeline.py
│   │   │   ├── groq_service.py
│   │   │   ├── health_logic.py
│   │   │   └── waqi_service.py
│   │   └── main.py
│   ├── .env.example
│   ├── requirements.txt             # No local model runtime packages
│   └── run.py
├── AeroGuard-ML-Service/
│   ├── app/
│   │   ├── api/routes/              # Health, model, and inference endpoints
│   │   ├── core/config.py
│   │   ├── models/                  # Original trained artifacts
│   │   ├── schemas/prediction.py
│   │   └── services/
│   │       ├── inference.py         # Existing inference implementation
│   │       └── preprocessors.py     # Existing feature pipeline
│   ├── tests/
│   ├── Dockerfile
│   └── requirements.txt             # Pinned artifact-compatible ML versions
├── frontend/                         # Existing React/Vite application
│   ├── src/
│   ├── .env.example
│   └── vercel.json                   # SPA route fallback
├── render.yaml
└── Readme.md
```

### API communication

1. The frontend calls only the Render backend, using `VITE_API_BASE_URL`.
2. The backend uses a reusable asynchronous HTTP client and `ML_SERVICE_URL` for inference requests.
3. The backend sends `Authorization: Bearer <ML_SERVICE_API_KEY>` to the Hugging Face service.
4. The ML service loads model files once during startup and validates requests before inference.
5. Backend routes normalize the internal ML response to retain existing frontend-facing API contracts.

Public ML-service endpoints:

- `GET /health` — process liveness.
- `GET /health/ready` — model and service readiness.
- `GET /models` — model availability and recorded metrics (authenticated).
- `POST /predict` — ensemble prediction for a validated 7 × 11 feature matrix (authenticated).
- `POST /predict/forecast` — existing hourly and multiday forecasts (authenticated).
- `POST /predict/xai` — existing TreeSHAP and measured-pollutant explanation (authenticated).
- `GET /predict/historical-series?days=90` — embedded SARIMA history for backend historical views (authenticated).

Existing browser-facing routes remain on the Render backend, including `/api/v1/forecast`, `/api/v1/models`, `/api/v1/analytics/xai`, and the historical and realtime AQI routes.

## Environment variables

Copy the relevant `.env.example` file for local development. Do not commit `.env` files or place backend/ML secrets in Vercel.

| Variable | Set in | Purpose |
|---|---|---|
| `VITE_API_BASE_URL` | Vercel / frontend `.env.local` | Render backend URL; never the Hugging Face URL |
| `ML_SERVICE_URL` | Render / backend `.env` | Hugging Face Space URL, without a trailing slash |
| `ML_SERVICE_API_KEY` | Render and Hugging Face Space Secrets | Shared random bearer token; configure the same value in both |
| `ML_SERVICE_TIMEOUT_SECONDS` | Render / backend `.env` | ML request timeout (default 300 seconds for cold starts) |
| `ML_SERVICE_CONNECT_TIMEOUT_SECONDS` | Render / backend `.env` | Connection timeout (default 15 seconds) |
| `MODEL_DIR` | Hugging Face Space / ML service `.env` | Model directory; Docker defaults to `/app/app/models` |
| `PORT` | Platform | Render assigns the backend port; Hugging Face uses 7860 |
| `REALTIME_AQI_API_KEY` | Render / backend `.env` | WAQI data provider token |
| `GROQ_API_KEY` | Render / backend `.env` | Groq AI briefing integration |
| `CORS_ORIGINS` | Render / backend `.env` | Explicit Vercel production origin and local development origins |
| `SECRET_KEY`, `JWT_SECRET_KEY` | Render / backend `.env` | Backend application signing secrets; set strong random values |

Use the remaining backend settings in `AeroGuard-Backend/.env.example` when applicable. Gemini and Qwen keys are not required by the current service implementation.

## Local development

Run each service in a separate terminal.

### 1. Start the ML service

```powershell
cd AeroGuard-ML-Service
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Set ML_SERVICE_API_KEY in .env to a strong random value.
python run.py
```

### 2. Start the main backend

```powershell
cd AeroGuard-Backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
Copy-Item .env.example .env
# Set ML_SERVICE_URL=http://127.0.0.1:7860 and use the same ML_SERVICE_API_KEY.
python run.py
```

The backend runs on port 8000 locally and uses Render's assigned `PORT` when deployed.

### 3. Start the frontend

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

The local frontend URL defaults to `http://localhost:5173`, with API requests sent to `http://localhost:8000`.

## Deployment

Deploy in this order so each dependent service is available before its caller:

### 1. Deploy ML inference to Hugging Face Spaces

1. Create a Space using the **Docker** SDK.
2. Install Git LFS and push the contents of `AeroGuard-ML-Service/` to the Space repository root, including `app/models/`. The SARIMA pickle is tracked with Git LFS.
3. Add a Space Secret named `ML_SERVICE_API_KEY` with a strong random value.
4. The Docker image serves Uvicorn on `0.0.0.0:7860`.
5. Verify `https://<space-name>.hf.space/health` and `/health/ready`. Readiness must report `ready: true`.

### 2. Deploy the main backend to Render

1. Connect the Git repository and use the root `render.yaml` Blueprint.
2. The service uses `AeroGuard-Backend/` as its root, pins Python to 3.11.9 via `.python-version` (also set in `render.yaml`), installs `requirements.txt`, runs `python run.py`, and checks `/health`. If configuring the service manually instead of using the Blueprint, ensure Render's Python version is set to 3.11.9; Python 3.14 is incompatible with the pinned Pydantic 2.6.1 dependency.
3. Set `ML_SERVICE_URL` to the Hugging Face Space URL and `ML_SERVICE_API_KEY` to the same secret used by the Space.
4. The Blueprint sets `CORS_ORIGINS` to `https://aero-guard-delta.vercel.app`. If configuring Render manually, set that exact origin (no trailing slash); add local origins only if needed. Also set WAQI and Groq keys and strong `SECRET_KEY` and `JWT_SECRET_KEY` values.
5. Verify the Render `/health` endpoint, then `/health/ready` to check Render-to-Hugging-Face readiness.

### 3. Deploy the frontend to Vercel

1. Set Vercel's **Root Directory** to `frontend/`.
2. Use the existing Vite build (`npm run build`) and output directory `dist`.
3. Add `VITE_API_BASE_URL=https://<your-render-service>.onrender.com`.
4. Deploy and verify navigation, realtime AQI, forecasts, analytics, and health insights. Refresh nested frontend routes to verify the SPA rewrite.

The Vercel environment must not contain `ML_SERVICE_URL` or `ML_SERVICE_API_KEY`.

## Cold starts and errors

Hugging Face's free CPU Spaces may sleep while idle. The first request can take several minutes while the container wakes and loads TensorFlow, XGBoost, SARIMA, and scaler artifacts. The backend allows up to 300 seconds for the ML request; the frontend ML-dependent requests allow 330 seconds and show a cold-start-specific timeout message. Requests are not automatically retried, to avoid duplicate inference work.

- If `/health` works but `/health/ready` does not, inspect the Space logs and confirm all model files exist.
- If Render returns 503 for predictions, check the Space status, Render's `ML_SERVICE_URL`, and shared API key.
- A 401/502 from inference usually indicates the Render and Space API keys do not match.
- A 504 indicates the configured request timeout elapsed; retry after verifying the Space has finished starting.
- CORS does not authenticate service requests. Keep the ML bearer key only in Render and Hugging Face secrets.

## Testing

From `AeroGuard-ML-Service/`, run the artifact-backed parity and authenticated API test:

```powershell
pip install -r requirements-test.txt
python -m pytest -q tests\test_inference_contract.py
```

From `frontend/`, run:

```powershell
npm run build
npx eslint src\api\apiConfig.js src\api\analyticsService.js src\api\historicalAnalysisService.js src\hooks\forcast6h.js
```

The ML service test loads the moved artifacts and checks the ensemble outputs against the original implementation for a fixed 7 × 11 input. The backend health endpoint is a liveness check and remains independent of Hugging Face availability; `/health/ready` checks the ML dependency.

## Existing functionality

- 6-hour and multiday AQI forecasts using the original LSTM, XGBoost, and SARIMA ensemble.
- Explainable AI using XGBoost TreeSHAP and observed WAQI pollutant values.
- Live AQI, historical trends, heatmaps, and personalized health guidance.
- Groq-powered briefings with the existing fallback behavior.

Built by Team 70 — CultBoyz for AIColegion 2026 at VESIT.
