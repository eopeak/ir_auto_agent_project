from __future__ import annotations

import hashlib
import time
from dataclasses import replace
from typing import Tuple

import numpy as np

from ir_auto_agent.hardware.interfaces import BlackbodyInterface, CameraInterface, MotionStageInterface
from ir_auto_agent.schemas import CameraInfo


class MockCamera(CameraInterface):
    """A deterministic mock camera.

    The generated radiometric frame intentionally contains model-dependent gain,
    offset and distance bias, so the fitting pipeline has meaningful work to do.
    """

    def __init__(self, hardware_id: str | None = None, emissivity: float = 0.98, focal_length_mm: float = 6.0):
        self.hardware_id = hardware_id or "IR-FUJI-A640-20260509-001"
        seed = int(hashlib.sha256(self.hardware_id.encode()).hexdigest()[:8], 16)
        self.rng = np.random.default_rng(seed)
        self.info = CameraInfo(
            hardware_id=self.hardware_id,
            vendor="DemoThermal",
            model_name=self._infer_model_name(self.hardware_id),
            sensor_width=640,
            sensor_height=480,
            focal_length_mm=focal_length_mm,
            emissivity=emissivity,
            firmware_version="mock-1.0.0",
        )
        # Hidden bias profile to be learned by calibration.
        self._gain = 0.984 + self.rng.normal(0, 0.006)
        self._offset = 0.55 + self.rng.normal(0, 0.12)
        self._distance_bias = 0.18 + self.rng.normal(0, 0.02)
        self._focus_distance = 1.0

    @staticmethod
    def _infer_model_name(hardware_id: str) -> str:
        if "A640" in hardware_id:
            return "A640"
        if "B320" in hardware_id:
            return "B320"
        return "UNKNOWN"

    def get_camera_info(self) -> CameraInfo:
        return self.info

    def set_emissivity(self, emissivity: float) -> None:
        self.info = replace(self.info, emissivity=emissivity)

    def set_focus_compensation(self, distance_m: float) -> None:
        self._focus_distance = distance_m

    def capture_radiometric_frame(self, target_temperature_c: float, distance_m: float) -> np.ndarray:
        h, w = self.info.sensor_height, self.info.sensor_width
        y = np.linspace(-1, 1, h).reshape(-1, 1)
        x = np.linspace(-1, 1, w).reshape(1, -1)
        radial = x * x + y * y
        fov_bias = 0.055 * radial
        focus_error = abs(distance_m - self._focus_distance)
        raw_center = (
            self._gain * target_temperature_c
            + self._offset
            + self._distance_bias * distance_m
            - 0.12 * (self.info.emissivity - 0.98)
            + 0.08 * focus_error
        )
        noise = self.rng.normal(0, 0.07 + 0.015 * distance_m, size=(h, w))
        return raw_center + fov_bias + noise


class MockBlackbody(BlackbodyInterface):
    def __init__(self, ambient_temperature_c: float = 24.0):
        self._target = ambient_temperature_c
        self._actual = ambient_temperature_c

    def set_temperature(self, temperature_c: float) -> None:
        self._target = float(temperature_c)
        # Mock device converges immediately but keeps a tiny residual.
        self._actual = self._target + np.random.default_rng(int(temperature_c * 100)).normal(0, 0.015)

    def wait_until_stable(self) -> None:
        time.sleep(0.01)

    def read_temperature(self) -> float:
        return float(self._actual)


class MockMotionStage(MotionStageInterface):
    def __init__(self):
        self.distance_m = 1.0

    def move_to_distance(self, distance_m: float) -> None:
        self.distance_m = float(distance_m)
        time.sleep(0.005)

    def align_target_to_fov_center(self) -> Tuple[float, float]:
        # In real VLA control this would use visual localization and motion action.
        return (0.0, 0.0)
