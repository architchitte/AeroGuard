from pathlib import Path
import joblib
import numpy as np
import sys

BASE_DIR = Path(__file__).resolve().parent / "app" / "models"
SCALER_PATH = BASE_DIR / "scaler_y.joblib"

print("--- Artifact Integrity Check ---")
print(f"Target: {SCALER_PATH}")

if not SCALER_PATH.exists():
    print(f"ERROR: File not found. Please ensure scaler_y.joblib is in {BASE_DIR}")
    sys.exit(1)

try:
    scaler = joblib.load(SCALER_PATH)
    print(f"Object Type: {type(scaler)}")

    attributes = ["scale_", "min_", "mean_", "n_features_in_"]
    found_attrs = [attr for attr in attributes if hasattr(scaler, attr)]

    if found_attrs:
        print("STATUS: SUCCESS")
        print(f"Fitted Attributes Found: {found_attrs}")
        if hasattr(scaler, "scale_"):
            print(f"Scale Snippet: {scaler.scale_}")

        n_features = getattr(scaler, "n_features_in_", 1)
        dummy_data = np.zeros((1, n_features))
        result = scaler.inverse_transform(dummy_data)
        print(f"Functional Test SUCCESS: inverse_transform(zeros) = {result}")
    else:
        print("STATUS: FAILURE")
        print("Reason: Scaler object found but contains no fitted attributes.")
        sys.exit(1)

except Exception as e:
    print("STATUS: CRITICAL ERROR")
    print(f"Error Message: {e}")
    sys.exit(1)
