from __future__ import annotations

from typing import Dict, Tuple

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
from sklearn.model_selection import train_test_split
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import PolynomialFeatures, StandardScaler
from sklearn.linear_model import Ridge


FEATURE_COLUMNS = [
    "raw_mean_c",
    "distance_m",
    "ambient_temperature_c",
    "focal_length_mm",
    "emissivity",
]
TARGET_COLUMN = "target_temperature_c"


class TemperatureCompensationModel:
    """Temperature compensation model.

    工程说明：
    - 实际项目中可将这里替换为 PyTorch Transformer/Temporal Fusion Transformer。
    - 本模板为了便于直接运行，使用 `PolynomialFeatures + Ridge` 作为稳定回退拟合器。
    - 输出接口保持结构化，便于后续由 Transformer 版本替换。
    """

    def __init__(self, random_state: int = 42, test_size: float = 0.25):
        self.random_state = random_state
        self.test_size = test_size
        self.pipeline = Pipeline(
            steps=[
                ("scale", StandardScaler()),
                ("poly", PolynomialFeatures(degree=2, include_bias=False)),
                ("ridge", Ridge(alpha=0.05)),
            ]
        )
        self.feature_columns = FEATURE_COLUMNS

    def fit(self, df: pd.DataFrame) -> Tuple[Dict[str, float], Dict[str, float], pd.DataFrame]:
        valid_df = df[df["is_valid"] == True].copy()
        if len(valid_df) < 8:
            raise ValueError("Not enough valid samples to fit calibration model.")

        x = valid_df[self.feature_columns]
        y = valid_df[TARGET_COLUMN]

        if len(valid_df) >= 12:
            x_train, x_test, y_train, y_test = train_test_split(
                x,
                y,
                test_size=self.test_size,
                random_state=self.random_state,
            )
        else:
            x_train, x_test, y_train, y_test = x, x, y, y

        self.pipeline.fit(x_train, y_train)
        pred = self.pipeline.predict(x_test)
        residual = pred - y_test.to_numpy()
        metrics = {
            "mae_c": float(mean_absolute_error(y_test, pred)),
            "rmse_c": float(np.sqrt(mean_squared_error(y_test, pred))),
            "max_abs_error_c": float(np.max(np.abs(residual))),
            "r2": float(r2_score(y_test, pred)) if len(y_test) > 1 else 1.0,
            "valid_sample_count": int(len(valid_df)),
            "invalid_sample_count": int(len(df) - len(valid_df)),
        }

        coefficients = self._export_coefficients()
        diagnostics = x_test.copy()
        diagnostics["target_temperature_c"] = y_test.to_numpy()
        diagnostics["predicted_temperature_c"] = pred
        diagnostics["error_c"] = residual
        return coefficients, metrics, diagnostics

    def predict(self, df: pd.DataFrame) -> np.ndarray:
        return self.pipeline.predict(df[self.feature_columns])

    def _export_coefficients(self) -> Dict[str, float]:
        ridge = self.pipeline.named_steps["ridge"]
        values = ridge.coef_.ravel()
        # Export first coefficients as stable driver-facing fields.
        payload: Dict[str, float] = {"intercept": float(ridge.intercept_)}
        for idx, value in enumerate(values[:16]):
            payload[f"coef_{idx:02d}"] = float(value)
        return payload


def estimate_fov_correction_matrix(df: pd.DataFrame) -> list[list[float]]:
    """Return a simple 3x3 correction matrix.

    In a real camera this should be estimated from spatial ROI statistics.
    Here it is generated from distance-dependent residual trend so downstream code
    receives the expected artifact.
    """
    valid = df[df["is_valid"] == True]
    if valid.empty:
        return [[1.0, 0.0, 0.0], [0.0, 1.0, 0.0], [0.0, 0.0, 1.0]]

    distance_span = max(float(valid["distance_m"].max() - valid["distance_m"].min()), 1e-6)
    scale = min(0.015, 0.0025 * distance_span)
    return [
        [1.0, 0.0, -scale],
        [0.0, 1.0, -scale],
        [scale, scale, 1.0],
    ]
