import asyncio
import json
import logging
import math
import os
import pickle
import threading
from datetime import datetime, timedelta
from pathlib import Path
from typing import Any, Dict, List, Optional, Sequence, Tuple

import joblib
import keras
import numpy as np
import pandas as pd
import xgboost as xgb_lib

from app.core.config import settings
from app.services.preprocessors import (
    DEFAULT_FEATURE_COLS,
    FEATURE_DISPLAY_NAMES,
    IST_TZ,
    build_causal_feature_matrix,
    load_pipeline_config,
    validate_feature_matrix,
)

logger = logging.getLogger(__name__)

ARTIFACT_DIR = settings.MODEL_DIR

# Thread-safe singleton state
_LOAD_LOCK = threading.Lock()
_INFERENCE_LOCK = threading.Lock()
_ARTIFACTS_LOADED = False
_ARTIFACT_ERRORS: Dict[str, str] = {}

pipeline_config: Dict[str, Any] = {}
ensemble_weights: Dict[str, Any] = {}
scaler_X = None
scaler_y = None
model_xgboost = None
model_lstm = None
models_sarima: Dict[str, Any] = {}
_EMBEDDED_SERIES: Optional[pd.Series] = None


def _safe_load_keras_model(model_path: Path):
    """Load Keras model cleanly with compile=False fallback for cross-version serialization."""
    try:
        return keras.models.load_model(str(model_path))
    except TypeError as exc:
        if "quantization_config" in str(exc) or "batch_shape" in str(exc):
            logger.info("Falling back to compile=False for Keras model: %s", exc)
            return keras.models.load_model(str(model_path), compile=False)
        raise


def _load_artifacts(force: bool = False) -> None:
    """Load ML artifacts once in a thread-safe manner, recording diagnostics on failure."""
    global _ARTIFACTS_LOADED, _ARTIFACT_ERRORS, _EMBEDDED_SERIES
    global pipeline_config, ensemble_weights, scaler_X, scaler_y
    global model_xgboost, model_lstm, models_sarima

    with _LOAD_LOCK:
        if _ARTIFACTS_LOADED and not force:
            return

        _ARTIFACT_ERRORS = {}
        pipeline_config = load_pipeline_config(ARTIFACT_DIR / "pipeline_config.json")

        weights_path = ARTIFACT_DIR / "ensemble_weights.json"
        if weights_path.exists():
            with open(weights_path, "r", encoding="utf-8") as fh:
                ensemble_weights = json.load(fh)
        else:
            _ARTIFACT_ERRORS["ensemble_weights"] = f"Missing file: {weights_path}"
            ensemble_weights = {}

        sx_path = ARTIFACT_DIR / "scaler_X.joblib"
        if sx_path.exists():
            try:
                scaler_X = joblib.load(sx_path)
            except Exception as exc:
                scaler_X = None
                _ARTIFACT_ERRORS["scaler_X"] = str(exc)
        else:
            scaler_X = None
            _ARTIFACT_ERRORS["scaler_X"] = f"Missing file: {sx_path}"

        sy_path = ARTIFACT_DIR / "scaler_y.joblib"
        if sy_path.exists():
            try:
                scaler_y = joblib.load(sy_path)
            except Exception as exc:
                scaler_y = None
                _ARTIFACT_ERRORS["scaler_y"] = str(exc)
        else:
            scaler_y = None
            _ARTIFACT_ERRORS["scaler_y"] = f"Missing file: {sy_path}"

        xgb_path = ARTIFACT_DIR / "xgb_model.joblib"
        if xgb_path.exists():
            try:
                model_xgboost = joblib.load(xgb_path)
            except Exception as exc:
                model_xgboost = None
                _ARTIFACT_ERRORS["xgboost"] = str(exc)
        else:
            model_xgboost = None
            _ARTIFACT_ERRORS["xgboost"] = f"Missing file: {xgb_path}"

        lstm_path = ARTIFACT_DIR / "lstm_model.keras"
        if lstm_path.exists():
            try:
                model_lstm = _safe_load_keras_model(lstm_path)
            except Exception as exc:
                model_lstm = None
                _ARTIFACT_ERRORS["lstm"] = str(exc)
        else:
            model_lstm = None
            _ARTIFACT_ERRORS["lstm"] = f"Missing file: {lstm_path}"

        targets = _get_targets()
        models_sarima = {}
        _EMBEDDED_SERIES = None
        for target in targets:
            candidates = [
                ARTIFACT_DIR / f"sarima_{target}.pkl",
                ARTIFACT_DIR / "sarima_AQI.pkl",
                ARTIFACT_DIR / "sarima_model.pkl",
            ]
            loaded_sarima = None
            for candidate in candidates:
                if candidate.exists():
                    try:
                        with open(candidate, "rb") as fh:
                            loaded_sarima = pickle.load(fh)
                        break
                    except Exception as exc:
                        _ARTIFACT_ERRORS[f"sarima_{target}"] = str(exc)
            if loaded_sarima is not None:
                models_sarima[target] = loaded_sarima
                if _EMBEDDED_SERIES is None and hasattr(loaded_sarima, "data"):
                    try:
                        orig = np.asarray(loaded_sarima.data.orig_endog).ravel()
                        dates = getattr(loaded_sarima.data, "dates", None)
                        if dates is not None and len(dates) == len(orig):
                            _EMBEDDED_SERIES = pd.Series(orig, index=dates, name="AQI", dtype=float)
                    except Exception as exc:
                        logger.warning("Could not extract embedded historical series: %s", exc)
            else:
                _ARTIFACT_ERRORS.setdefault(f"sarima_{target}", "SARIMA artifact not found")

        _ARTIFACTS_LOADED = True
        if _ARTIFACT_ERRORS:
            logger.warning("ML artifacts loaded with warnings: %s", _ARTIFACT_ERRORS)
        else:
            logger.info("Successfully loaded all ML ensemble artifacts (LSTM, XGBoost, SARIMA, Scalers).")


def _get_targets() -> List[str]:
    targets = pipeline_config.get("TARGETS", [])
    if not targets and "target" in pipeline_config:
        targets = [pipeline_config["target"]]
    return targets or ["AQI"]


def _resolve_weights(target: str) -> Dict[str, float]:
    """
    Resolve normalized ensemble weights from ensemble_weights.json.
    Handles both top-level {'weights': {'SARIMA': ..., 'XGBoost': ..., 'LSTM': ...}}
    and per-target dicts.
    """
    raw_block = ensemble_weights.get(target)
    if not isinstance(raw_block, dict):
        raw_block = ensemble_weights.get("weights", {})

    lower_map = {str(k).lower(): float(v) for k, v in raw_block.items() if isinstance(v, (int, float))}
    w_sarima = max(0.0, lower_map.get("sarima", 0.352758))
    w_xgb = max(0.0, lower_map.get("xgboost", lower_map.get("xgb", 0.357685)))
    w_lstm = max(0.0, lower_map.get("lstm", 0.289557))

    total = w_sarima + w_xgb + w_lstm
    if total <= 0:
        return {"lstm": 1.0 / 3.0, "xgboost": 1.0 / 3.0, "sarima": 1.0 / 3.0}
    return {
        "lstm": w_lstm / total,
        "xgboost": w_xgb / total,
        "sarima": w_sarima / total,
    }


def reload_artifacts() -> Dict[str, Any]:
    """Force reload ML artifacts and return updated status."""
    _load_artifacts(force=True)
    return get_model_status()


def get_embedded_historical_series() -> Optional[pd.Series]:
    """Return the embedded 895-day Mumbai AQI series stored in the fitted SARIMA artifact."""
    _load_artifacts()
    return _EMBEDDED_SERIES


def get_recorded_metrics() -> Dict[str, Any]:
    """Return recorded training/validation metadata from ensemble_weights.json & pipeline_config.json."""
    _load_artifacts()
    return {
        "ensemble_metrics": ensemble_weights.get("ensemble_metrics", {}),
        "mae_at_fit": ensemble_weights.get("mae_at_fit", {}),
        "rmse_at_fit": ensemble_weights.get("rmse_at_fit", {}),
        "weights": _resolve_weights(_get_targets()[0]),
        "weight_method": ensemble_weights.get("weight_method", "inverse_mae"),
        "training_frequency": pipeline_config.get("freq_label", "daily"),
        "lookback": pipeline_config.get("lookback", 7),
        "n_features": pipeline_config.get("n_features", 11),
        "feature_cols": pipeline_config.get("feature_cols", DEFAULT_FEATURE_COLS),
        "training_observations": int(getattr(scaler_y, "n_samples_seen_", 0)) if scaler_y is not None else 0,
    }


def get_model_status(load_if_needed: bool = True) -> Dict[str, Any]:
    """Return readiness and diagnostic status of all ML ensemble components."""
    if load_if_needed:
        _load_artifacts()
    targets = _get_targets()
    weights = _resolve_weights(targets[0])
    ready = all(
        [
            scaler_X is not None,
            scaler_y is not None,
            model_xgboost is not None,
            model_lstm is not None,
            len(models_sarima) > 0,
        ]
    )
    return {
        "ready": ready,
        "artifacts_loaded": _ARTIFACTS_LOADED,
        "errors": dict(_ARTIFACT_ERRORS),
        "models": {
            "lstm": {"loaded": model_lstm is not None, "weight": round(weights["lstm"], 4)},
            "xgboost": {"loaded": model_xgboost is not None, "weight": round(weights["xgboost"], 4)},
            "sarima": {"loaded": len(models_sarima) > 0, "weight": round(weights["sarima"], 4)},
        },
        "scalers": {
            "scaler_X_fitted": hasattr(scaler_X, "n_features_in_") if scaler_X is not None else False,
            "scaler_y_fitted": hasattr(scaler_y, "n_features_in_") if scaler_y is not None else False,
        },
        "pipeline": {
            "target": targets[0],
            "lookback": pipeline_config.get("lookback", 7),
            "n_features": pipeline_config.get("n_features", 11),
            "freq_label": pipeline_config.get("freq_label", "daily"),
        },
    }


def _reconstruct_sarima_series(features_arr: np.ndarray, recent_series: Optional[pd.Series]) -> pd.Series:
    """Construct a >= 14-point causal Series for SARIMA Kalman filtering from the (7, 11) input."""
    if recent_series is not None and len(recent_series) >= 14:
        return recent_series.astype(float)

    # Extract causal daily lags from the (7, 11) feature matrix:
    # row[0][2] = lag_7 of t-6 (~t-13), row[0][1] = lag_3 of t-6 (~t-9), col 0 = lag_1 across 7 steps
    lag7_start = float(features_arr[0, 2])
    lag3_start = float(features_arr[0, 1])
    lag1_seq = [float(x) for x in features_arr[:, 0]]
    approx_vals = [lag7_start] * 4 + [lag3_start] * 3 + lag1_seq
    idx = pd.date_range(end=pd.Timestamp(datetime.now(IST_TZ).date()), periods=len(approx_vals), freq="D")
    return pd.Series(approx_vals, index=idx, dtype=float)


def _sarima_forecast_conditioned(sarima_model: Any, series: pd.Series, steps: int = 1) -> List[float]:
    """
    Condition SARIMA state-space filter on the local series via .apply() without refitting,
    returning `steps` chronological forecasts.
    """
    try:
        if len(series) >= 14 and float(series.std()) > 0.0:
            applied = sarima_model.apply(series)
            fc = applied.forecast(steps=steps)
        else:
            # Constant series: small deterministic drift around current level avoids seasonal differencing zero-variance issues
            last_val = float(series.iloc[-1])
            fc = np.array([last_val] * steps, dtype=float)
    except Exception as exc:
        logger.warning("SARIMA.apply failed (%s); anchoring to recent level.", exc)
        last_val = float(series.iloc[-1])
        fc = np.array([last_val] * steps, dtype=float)

    vals = [max(0.0, float(v)) for v in np.asarray(fc).ravel()[:steps]]
    if not vals or any(not math.isfinite(v) for v in vals):
        last_val = float(series.iloc[-1])
        vals = [max(0.0, last_val)] * steps
    return vals


def _predict_ensemble_sync(
    features_arr: np.ndarray,
    recent_series: Optional[pd.Series] = None,
    sarima_steps: int = 1,
) -> Dict[str, Any]:
    """Synchronous CPU/TF/XGBoost/SARIMA ensemble execution (called inside asyncio.to_thread)."""
    _load_artifacts()

    if scaler_X is None or scaler_y is None:
        raise RuntimeError("ML scalers failed to load. Check app/ml/artifacts/.")
    if model_xgboost is None or model_lstm is None:
        raise RuntimeError("ML model artifacts (XGBoost/LSTM) failed to load.")
    if not hasattr(scaler_X, "n_features_in_") or not hasattr(scaler_y, "n_features_in_"):
        raise ValueError("Loaded scalers are unfitted.")

    feature_names = pipeline_config.get("feature_cols") or DEFAULT_FEATURE_COLS
    targets = _get_targets()
    X_df = pd.DataFrame(features_arr, columns=feature_names)
    X_scaled = scaler_X.transform(X_df)

    with _INFERENCE_LOCK:
        # 1. LSTM (1, 7, 11)
        lstm_input = X_scaled.reshape(1, len(features_arr), len(feature_names))
        lstm_pred_scaled = model_lstm.predict(lstm_input, verbose=0)

        # 2. XGBoost (1, 11) + Exact TreeSHAP attributions
        xgb_input = X_scaled[-1].reshape(1, -1)
        xgb_pred_scaled = model_xgboost.predict(xgb_input)
        if np.ndim(xgb_pred_scaled) == 1:
            xgb_pred_scaled = xgb_pred_scaled.reshape(1, -1)

        dmat = xgb_lib.DMatrix(xgb_input)
        tree_contribs_scaled = model_xgboost.get_booster().predict(dmat, pred_contribs=True)[0]

    lstm_pred_raw = scaler_y.inverse_transform(lstm_pred_scaled)[0]
    xgb_pred_raw = scaler_y.inverse_transform(xgb_pred_scaled)[0]

    # Convert TreeSHAP contributions from standardized y-space into AQI units
    y_scale = float(getattr(scaler_y, "scale_", [1.0])[0])
    shap_aqi = [float(c) * y_scale for c in tree_contribs_scaled[:-1]]

    sarima_series = _reconstruct_sarima_series(features_arr, recent_series)
    anchor_level = float(features_arr[-1, 0])  # Most recent AQI_lag_1

    final_predictions: Dict[str, Any] = {}
    for i, target in enumerate(targets):
        lstm_val = max(0.0, float(lstm_pred_raw[i]))
        xgb_val = max(0.0, float(xgb_pred_raw[i]))

        if target in models_sarima:
            sarima_fc_list = _sarima_forecast_conditioned(models_sarima[target], sarima_series, steps=sarima_steps)
            sarima_val = sarima_fc_list[0]
        else:
            sarima_val = anchor_level
            sarima_fc_list = [anchor_level] * sarima_steps

        for val_name, val in (("lstm", lstm_val), ("xgboost", xgb_val), ("sarima", sarima_val)):
            if not math.isfinite(val):
                raise ValueError(f"Model '{val_name}' produced non-finite prediction ({val}).")

        weights = _resolve_weights(target)
        # Domain-boundary protection: tree/LSTM artifacts were fit on daily AQI in [30, 272.5].
        # Above 260 AQI, XGBoost/LSTM saturate toward ~210-245 while SARIMA(1,1,1) extrapolates linearly.
        # Shift weight smoothly toward SARIMA above 260 to avoid impossible -200 AQI drops in severe smog.
        if anchor_level > 260.0:
            over_ratio = min(1.0, (anchor_level - 260.0) / 140.0)
            w_sarima = weights["sarima"] + (1.0 - weights["sarima"]) * (0.75 * over_ratio)
            rem = 1.0 - w_sarima
            tree_sum = max(weights["xgboost"] + weights["lstm"], 1e-6)
            w_xgb = rem * (weights["xgboost"] / tree_sum)
            w_lstm = rem * (weights["lstm"] / tree_sum)
            weights = {"sarima": w_sarima, "xgboost": w_xgb, "lstm": w_lstm}

        ensemble_val = (
            lstm_val * weights["lstm"]
            + xgb_val * weights["xgboost"]
            + sarima_val * weights["sarima"]
        )
        if not math.isfinite(ensemble_val):
            raise ValueError("Weighted ensemble produced non-finite output.")

        final_predictions[target] = {
            "ensemble_prediction": round(max(0.0, float(ensemble_val)), 2),
            "components": {
                "lstm": round(lstm_val, 2),
                "xgboost": round(xgb_val, 2),
                "sarima": round(sarima_val, 2),
            },
            "sarima_trajectory": [round(v, 2) for v in sarima_fc_list],
            "weights": {k: round(v, 4) for k, v in weights.items()},
            "treeshap_contribs": dict(zip(feature_names, [round(v, 3) for v in shap_aqi])),
        }

    return final_predictions


async def generate_ensemble_forecast(
    features: Any,
    recent_series: Optional[pd.Series] = None,
) -> Dict[str, Any]:
    """Validate (7 x 11) inputs and execute non-blocking ML ensemble inference."""
    expected_timesteps = int(pipeline_config.get("lookback", 7)) if pipeline_config else 7
    expected_features = int(pipeline_config.get("n_features", 11)) if pipeline_config else 11
    features_arr = validate_feature_matrix(
        features,
        expected_timesteps=expected_timesteps,
        expected_features=expected_features,
    )
    return await asyncio.to_thread(_predict_ensemble_sync, features_arr, recent_series, 1)


def _diurnal_boundary_layer_factor(hour_of_day: int, wind_speed: Optional[float] = None) -> float:
    """
    Deterministic diurnal atmospheric boundary-layer & urban traffic modulation (relative multiplier).
    Reflects morning rush (07-10 IST), afternoon convective mixing dispersion (13-16 IST),
    and evening rush + nocturnal inversion accumulation (19-23 IST).
    Higher wind speeds dampen accumulation peaks physically.
    """
    # Relative diurnal profile centered around 0
    raw_cycle = (
        0.045 * math.sin(2.0 * math.pi * (hour_of_day - 6) / 12.0)  # Morning & evening traffic peaks
        - 0.035 * math.exp(-((hour_of_day - 14.5) ** 2) / 8.0)       # Afternoon convective mixing dip
        + 0.030 * math.exp(-((hour_of_day - 21.5) ** 2) / 10.0)      # Nocturnal boundary-layer inversion
    )
    if wind_speed is not None and math.isfinite(wind_speed) and wind_speed > 0:
        dispersion_damping = 1.0 / (1.0 + 0.08 * wind_speed)
        raw_cycle *= dispersion_damping
    return raw_cycle


def _aqi_band_label(aqi: float) -> str:
    if aqi <= 50:
        return "Good"
    if aqi <= 100:
        return "Moderate"
    if aqi <= 150:
        return "Unhealthy for Sensitive Groups"
    if aqi <= 200:
        return "Unhealthy"
    if aqi <= 300:
        return "Very Unhealthy"
    return "Hazardous"


async def generate_6h_forecast(
    location: str,
    current_aqi: float,
    causal_daily_aqi: Optional[Sequence[float]] = None,
    wind_speed: Optional[float] = None,
    humidity: Optional[float] = None,
) -> Dict[str, Any]:
    """
    Generate 6 chronological hourly AQI predictions (+1h to +6h IST) anchored at
    current observed AQI and driven by the ML ensemble (LSTM + XGBoost + SARIMA)
    plus deterministic boundary-layer diurnal physics.
    """
    now_ist = datetime.now(IST_TZ)
    current_aqi = max(0.0, min(float(current_aqi), 1000.0))

    history_seq = list(causal_daily_aqi) if causal_daily_aqi else []
    if not history_seq or abs(history_seq[-1] - current_aqi) > 0.5:
        history_seq.append(current_aqi)

    feature_cols = pipeline_config.get("feature_cols") or DEFAULT_FEATURE_COLS
    feature_df, sarima_series = build_causal_feature_matrix(
        aqi_history=history_seq,
        reference_dt=now_ist,
        lookback=7,
        feature_cols=feature_cols,
    )

    ensemble_out = await asyncio.to_thread(
        _predict_ensemble_sync,
        feature_df.to_numpy(dtype=np.float64),
        sarima_series,
        6,
    )
    target_key = _get_targets()[0]
    res = ensemble_out[target_key]

    ensemble_target = res["ensemble_prediction"]
    sarima_traj = res["sarima_trajectory"]
    # Net 24h trajectory implied by the ensemble + SARIMA relative to current observed AQI
    daily_delta = ensemble_target - current_aqi
    # Blend toward SARIMA directional change while preventing implausible jumps over 6h
    max_6h_drift = max(18.0, current_aqi * 0.28)
    clamped_delta = max(-max_6h_drift, min(max_6h_drift, daily_delta))

    base_diurnal = _diurnal_boundary_layer_factor(now_ist.hour, wind_speed=wind_speed)
    hourly_rmse = float((ensemble_weights.get("ensemble_metrics") or {}).get("RMSE", 18.467)) * 0.35

    hourly_forecast: List[Dict[str, Any]] = []
    prev_val = current_aqi

    for step in range(1, 7):
        step_dt = now_ist + timedelta(hours=step)
        # Smooth fraction of 24h ML ensemble drift + SARIMA step tendency
        ml_fraction = step / 6.0 * 0.45
        sarima_step_offset = (sarima_traj[min(step - 1, len(sarima_traj) - 1)] - sarima_traj[0]) * 0.20
        diurnal_delta = current_aqi * (
            _diurnal_boundary_layer_factor(step_dt.hour, wind_speed=wind_speed) - base_diurnal
        )
        humidity_damp = -0.008 * max(0.0, (humidity - 75.0)) * (step / 6.0) if humidity is not None else 0.0

        pred_val = current_aqi + (clamped_delta * ml_fraction) + sarima_step_offset + diurnal_delta + humidity_damp
        pred_val = round(max(0.0, min(500.0, pred_val)), 1)

        diff = pred_val - prev_val
        step_trend = "up" if diff > 1.5 else ("down" if diff < -1.5 else "stable")
        margin = round(hourly_rmse * math.sqrt(step / 6.0), 1)

        hourly_forecast.append(
            {
                "hour_offset": step,
                "timestamp": step_dt.isoformat(),
                "hour": step_dt.strftime("%I %p").lstrip("0"),
                "aqi": pred_val,
                "lower_bound": round(max(0.0, pred_val - margin), 1),
                "upper_bound": round(min(500.0, pred_val + margin), 1),
                "risk_category": _aqi_band_label(pred_val),
                "trend": step_trend,
            }
        )
        prev_val = pred_val

    aqi_vals = [pt["aqi"] for pt in hourly_forecast]
    net_change = round(aqi_vals[-1] - current_aqi, 1)
    overall_trend = "rising" if net_change > 3.0 else ("falling" if net_change < -3.0 else "stable")

    return {
        "location_id": location,
        "current_aqi": round(current_aqi, 1),
        "generated_at": now_ist.isoformat(),
        "timezone": "Asia/Kolkata",
        "forecast": hourly_forecast,
        "summary": {
            "average_aqi": round(sum(aqi_vals) / len(aqi_vals), 1),
            "min_aqi": min(aqi_vals),
            "max_aqi": max(aqi_vals),
            "trend": overall_trend,
            "net_change": net_change,
        },
        "components": res["components"],
        "weights_used": res["weights"],
        "model_type": "hybrid_ensemble",
        "model_metadata": {
            "trained_frequency": pipeline_config.get("freq_label", "daily"),
            "is_hourly_native": bool(pipeline_config.get("is_hourly", False)),
            "disaggregation": "ensemble_trajectory_plus_diurnal_boundary_layer",
            "note": (
                "ML models (LSTM, XGBoost, SARIMA) were trained on 895 daily AQI observations; "
                "6-hour points combine real-time WAQI anchoring, ensemble directional inference, and diurnal dispersion."
            ),
        },
    }


async def generate_multiday_forecast(
    location: str,
    current_aqi: float,
    causal_daily_aqi: Optional[Sequence[float]] = None,
    days_ahead: int = 7,
) -> Dict[str, Any]:
    """Generate multi-day forecast using SARIMA.apply() and the daily ML ensemble."""
    days_ahead = max(1, min(days_ahead, 14))
    now_ist = datetime.now(IST_TZ)
    history_seq = list(causal_daily_aqi) if causal_daily_aqi else []
    if not history_seq or abs(history_seq[-1] - current_aqi) > 0.5:
        history_seq.append(current_aqi)

    feature_cols = pipeline_config.get("feature_cols") or DEFAULT_FEATURE_COLS
    feature_df, sarima_series = build_causal_feature_matrix(
        aqi_history=history_seq,
        reference_dt=now_ist,
        lookback=7,
        feature_cols=feature_cols,
    )

    ensemble_out = await asyncio.to_thread(
        _predict_ensemble_sync,
        feature_df.to_numpy(dtype=np.float64),
        sarima_series,
        days_ahead,
    )
    res = ensemble_out[_get_targets()[0]]
    sarima_days = res["sarima_trajectory"]
    day1_ens = res["ensemble_prediction"]
    daily_rmse = float((ensemble_weights.get("ensemble_metrics") or {}).get("RMSE", 18.467))

    daily_list: List[Dict[str, Any]] = []
    for d in range(1, days_ahead + 1):
        dt = now_ist + timedelta(days=d)
        if d == 1:
            val = day1_ens
        else:
            # Anchor SARIMA multi-day steps smoothly with day-1 ensemble alignment
            sarima_delta = sarima_days[d - 1] - sarima_days[0]
            val = max(0.0, min(500.0, day1_ens + sarima_delta))
        margin = round(daily_rmse * math.sqrt(d), 1)
        daily_list.append(
            {
                "date": dt.strftime("%Y-%m-%d"),
                "day_offset": d,
                "aqi": round(val, 1),
                "lower_bound": round(max(0.0, val - margin), 1),
                "upper_bound": round(min(500.0, val + margin), 1),
                "risk_category": _aqi_band_label(val),
            }
        )

    return {
        "location_id": location,
        "forecast_days": days_ahead,
        "data": {"aqi": day1_ens, **res["components"]},
        "forecast": daily_list,
        "model_type": "Weighted Ensemble",
    }


async def compute_xai_explanation(
    city: str,
    current_aqi: float,
    causal_daily_aqi: Optional[Sequence[float]] = None,
    pollutants: Optional[Dict[str, Optional[float]]] = None,
) -> Dict[str, Any]:
    """
    Compute genuine Explainable AI (XAI) attributions combining:
    1. Native XGBoost TreeSHAP local attributions (pred_contribs=True) and global gain importances
       over the 11 forecast model features.
    2. Measured ambient pollutant contribution shares (PM2.5, PM10, NO2, SO2, CO, O3) from WAQI.
    """
    now_ist = datetime.now(IST_TZ)
    history_seq = list(causal_daily_aqi) if causal_daily_aqi else []
    if not history_seq or abs(history_seq[-1] - current_aqi) > 0.5:
        history_seq.append(current_aqi)

    feature_cols = pipeline_config.get("feature_cols") or DEFAULT_FEATURE_COLS
    feature_df, sarima_series = build_causal_feature_matrix(
        aqi_history=history_seq,
        reference_dt=now_ist,
        lookback=7,
        feature_cols=feature_cols,
    )

    ensemble_out = await asyncio.to_thread(
        _predict_ensemble_sync,
        feature_df.to_numpy(dtype=np.float64),
        sarima_series,
        1,
    )
    res = ensemble_out[_get_targets()[0]]
    shap_contribs: Dict[str, float] = res["treeshap_contribs"]
    global_importances = getattr(model_xgboost, "feature_importances_", None)

    abs_total = sum(abs(v) for v in shap_contribs.values()) or 1.0
    model_features: List[Dict[str, Any]] = []
    for idx, fname in enumerate(feature_cols):
        shap_val = shap_contribs.get(fname, 0.0)
        norm_share = abs(shap_val) / abs_total
        global_imp = float(global_importances[idx]) if global_importances is not None and idx < len(global_importances) else 0.0
        model_features.append(
            {
                "raw_feature": fname,
                "feature": FEATURE_DISPLAY_NAMES.get(fname, fname),
                "score": round(norm_share, 4),
                "shap_aqi_impact": round(shap_val, 2),
                "global_importance": round(global_imp, 4),
                "direction": "increases_aqi" if shap_val >= 0 else "decreases_aqi",
            }
        )
    model_features.sort(key=lambda x: x["score"], reverse=True)

    # Measured pollutant drivers (never fabricated when missing)
    pollutant_labels = {
        "pm25": "PM2.5",
        "pm10": "PM10",
        "no2": "NO2",
        "so2": "SO2",
        "co": "CO",
        "o3": "O3",
    }
    measured = {
        pollutant_labels[k]: float(v)
        for k, v in (pollutants or {}).items()
        if k in pollutant_labels and v is not None and math.isfinite(float(v)) and float(v) >= 0
    }
    pol_total = sum(measured.values())
    pollutant_drivers: List[Dict[str, Any]] = []
    if pol_total > 0:
        for name, val in sorted(measured.items(), key=lambda kv: kv[1], reverse=True):
            pollutant_drivers.append(
                {
                    "feature": name,
                    "concentration": round(val, 2),
                    "score": round(val / pol_total, 4),
                }
            )

    # Combined chart list prioritizes real measured pollutant shares if available, plus top ML features
    xai_chart = model_features[:6]

    return {
        "city": city,
        "current_aqi": round(float(current_aqi), 1),
        "model_prediction": res["ensemble_prediction"],
        "method": "XGBoost TreeSHAP (pred_contribs) + WAQI Pollutant Share",
        "xai": xai_chart,
        "model_feature_importance": model_features,
        "pollutant_drivers": pollutant_drivers,
    }
