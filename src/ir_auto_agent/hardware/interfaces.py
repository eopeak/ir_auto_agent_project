from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Tuple

import numpy as np

from ir_auto_agent.schemas import CameraInfo


class CameraInterface(ABC):
    @abstractmethod
    def get_camera_info(self) -> CameraInfo:
        raise NotImplementedError

    @abstractmethod
    def set_emissivity(self, emissivity: float) -> None:
        raise NotImplementedError

    @abstractmethod
    def set_focus_compensation(self, distance_m: float) -> None:
        raise NotImplementedError

    @abstractmethod
    def capture_radiometric_frame(self, target_temperature_c: float, distance_m: float) -> np.ndarray:
        """Return a 2D radiometric temperature frame in Celsius."""
        raise NotImplementedError


class BlackbodyInterface(ABC):
    @abstractmethod
    def set_temperature(self, temperature_c: float) -> None:
        raise NotImplementedError

    @abstractmethod
    def wait_until_stable(self) -> None:
        raise NotImplementedError

    @abstractmethod
    def read_temperature(self) -> float:
        raise NotImplementedError


class MotionStageInterface(ABC):
    @abstractmethod
    def move_to_distance(self, distance_m: float) -> None:
        raise NotImplementedError

    @abstractmethod
    def align_target_to_fov_center(self) -> Tuple[float, float]:
        """Return target center offset in normalized image coordinates."""
        raise NotImplementedError
