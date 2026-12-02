import json
import math
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any, List, Optional, Sequence, Tuple

import numpy as np
import pandas as pd

IST_TZ = timezone(timedelta(hours=5, minutes=30))

DEFAULT_FEATURE_COLS: List[str] = [
    "AQI_lag_1",
    "AQI_lag_3",
    "AQI_lag_7",
    "AQI_rmean_3",
    "AQI_rstd_3",
    "AQI_rmean_7",
    "AQI_rstd_7",
    "dow_sin",
    "dow_cos",
    "month_sin",
    "month_cos",
]

FEATURE_DISPLAY_NAMES: dict[str, str] = {
    "AQI_lag_1": "Yesterday AQI (t-1)",
    "AQI_lag_3": "3-Day Lag AQI (t-3)",
    "AQI_lag_7": "Weekly Lag AQI (t-7)",
    "AQI_rmean_3": "3-Day Rolling Mean",
    "AQI_rstd_3": "3-Day Volatility",
    "AQI_rmean_7": "7-Day Rolling Mean",
    "AQI_rstd_7": "7-Day Volatility",
    "dow_sin": "Day-of-Week Cycle (sin)",
    "dow_cos": "Day-of-Week Cycle (cos)",
    "month_sin": "Seasonal Cycle (sin)",
    "month_cos": "Seasonal Cycle (cos)",
}


def load_pipeline_config(config_path: Optional[Path] = None) -> dict:
    if config_path is None:
        config_path = Path(__file__).resolve().parent / "artifacts" / "pipeline_config.json"
    if not config_path.exists():
        return {
            "target": "AQI",
            "feature_cols": DEFAULT_FEATURE_COLS,
            "lookback": 7,
            "n_features": 11,
            "freq_label": "daily",
            "is_hourly": False,
        }
    with open(config_path, "r", encoding="utf-8") as fh:
        return json.load(fh)


def validate_feature_matrix(
    features: Any,
    expected_timesteps: int = 7,
    expected_features: int = 11,
) -> np.ndarray:
    """
    Validate and convert a 2D lookback feature matrix to float64 numpy array.
    Rejects wrong shapes, non-numeric entries, NaN/Inf, and negative AQI lag/rolling features.
    """
    if not isinstance(features, (list, tuple, np.ndarray)):
        raise ValueError("Features must be a 2D array or list of numeric rows.")

    try:
        arr = np.asarray(features, dtype=np.float64)
    except (TypeError, ValueError) as exc:
        raise ValueError(f"Features must contain only valid finite numeric values: {exc}") from exc

    if arr.ndim != 2:
        raise ValueError(f"Expected 2D feature matrix, got shape {arr.shape}.")

    if arr.shape != (expected_timesteps, expected_features):
        raise ValueError(
            f"Invalid feature dimensions: expected ({expected_timesteps}, {expected_features}), got {arr.shape}."
        )

    if not np.all(np.isfinite(arr)):
        raise ValueError("Feature matrix contains NaN or infinite values.")

    # Columns 0..6 are AQI lags and rolling means/stds which must be non-negative and physically plausible
    if np.any(arr[:, :7] < 0):
        raise ValueError("AQI lag and rolling features (columns 0-6) cannot be negative.")
    if np.any(arr[:, :3] > 1000):
        raise ValueError("AQI lag features exceed physically plausible bounds (0-1000).")

    # Columns 7..10 are sine/cosine cyclical encodings in [-1, 1]
    if np.any(np.abs(arr[:, 7:11]) > 1.001):
        raise ValueError("Cyclical calendar features (columns 7-10) must lie in [-1, 1].")

    return arr


def sanitize_aqi_observations(values: Sequence[Optional[float]]) -> List[float]:
    """
    Causally sanitize an ordered sequence of AQI observations (oldest -> newest).
    Interior missing values are forward-filled causally (never using future values);
    leading missing values are filled with the earliest valid observation.
    """
    if not values:
        raise ValueError("At least one AQI observation is required.")

    cleaned: List[Optional[float]] = []
    for v in values:
        if v is None:
            cleaned.append(None)
            continue
        try:
            f = float(v)
        except (TypeError, ValueError):
            cleaned.append(None)
            continue
        if not math.isfinite(f) or f < 0:
            cleaned.append(None)
        else:
            cleaned.append(min(f, 1000.0))

    valid_vals = [v for v in cleaned if v is not None]
    if not valid_vals:
        raise ValueError("All AQI observations are missing or invalid.")

    first_valid = valid_vals[0]
    result: List[float] = []
    last_seen = first_valid
    for v in cleaned:
        if v is None:
            result.append(last_seen)
        else:
            last_seen = v
            result.append(v)
    return result


def build_causal_feature_matrix(
    aqi_history: Sequence[Optional[float]],
    reference_dt: Optional[datetime] = None,
    lookback: int = 7,
    feature_cols: Optional[List[str]] = None,
) -> Tuple[pd.DataFrame, pd.Series]:
    """
    Build the exact causal (lookback x 11) feature DataFrame expected by the trained
    XGBoost/LSTM/Scaler pipeline, plus a causal daily Series (>= 14 days) for SARIMA.

    Uses strictly shift(1) before rolling statistics so no future target leakage occurs.
    """
    if feature_cols is None:
        feature_cols = DEFAULT_FEATURE_COLS

    clean_vals = sanitize_aqi_observations(aqi_history)
    if reference_dt is None:
        reference_dt = datetime.now(IST_TZ)

    # Ensure at least 14 points for lookback=7 + max_lag=7 and stable SARIMA seasonal filtering
    min_history = max(14, lookback + 7)
    if len(clean_vals) < min_history:
        pad_count = min_history - len(clean_vals)
        # Causal backward pad using the earliest available observation (never peeking forward)
        earliest = clean_vals[0]
        clean_vals = [earliest] * pad_count + clean_vals

    end_date = pd.Timestamp(reference_dt.date())
    date_index = pd.date_range(end=end_date, periods=len(clean_vals), freq="D")
    series = pd.Series(clean_vals, index=date_index, name="AQI", dtype=float)

    df = pd.DataFrame({"AQI": series})
    df["AQI_lag_1"] = df["AQI"].shift(1)
    df["AQI_lag_3"] = df["AQI"].shift(3)
    df["AQI_lag_7"] = df["AQI"].shift(7)

    # Strictly causal rolling stats (up to t-1, matching training pipeline)
    shifted = df["AQI"].shift(1)
    df["AQI_rmean_3"] = shifted.rolling(3).mean()
    df["AQI_rstd_3"] = shifted.rolling(3).std().fillna(0.0)
    df["AQI_rmean_7"] = shifted.rolling(7).mean()
    df["AQI_rstd_7"] = shifted.rolling(7).std().fillna(0.0)

    df["dow_sin"] = np.sin(2.0 * np.pi * df.index.dayofweek / 7.0)
    df["dow_cos"] = np.cos(2.0 * np.pi * df.index.dayofweek / 7.0)
    df["month_sin"] = np.sin(2.0 * np.pi * df.index.month / 12.0)
    df["month_cos"] = np.cos(2.0 * np.pi * df.index.month / 12.0)

    df_valid = df.dropna().tail(lookback)
    if len(df_valid) < lookback:
        raise ValueError(f"Insufficient history to construct {lookback} lookback rows.")

    return df_valid[feature_cols].copy(), series
