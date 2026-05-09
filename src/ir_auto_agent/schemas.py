from __future__ import annotations

from dataclasses import dataclass, asdict
from pathlib import Path
from typing import Any, Dict, List


@dataclass(frozen=True)
class CameraInfo:
    hardware_id: str
    vendor: str
    model_name: str
    sensor_width: int
    sensor_height: int
    focal_length_mm: float
    emissivity: float
    firmware_version: str


@dataclass(frozen=True)
class TestCondition:
    target_temperature_c: float
    distance_m: float
    repeat_index: int
    frames_per_sample: int


@dataclass
class SampleRecord:
    hardware_id: str
    model_name: str
    target_temperature_c: float
    distance_m: float
    repeat_index: int
    frames_per_sample: int
    raw_mean_c: float
    raw_std_c: float
    raw_min_c: float
    raw_max_c: float
    ambient_temperature_c: float
    focal_length_mm: float
    emissivity: float
    is_valid: bool
    invalid_reason: str

    def to_dict(self) -> Dict[str, Any]:
        return asdict(self)


@dataclass
class CalibrationResult:
    camera_info: CameraInfo
    coefficients: Dict[str, float]
    fov_correction_matrix: List[List[float]]
    metrics: Dict[str, float]
    review_passed: bool
    samples_csv_path: Path
    report_path: Path
    json_path: Path
    commit_log_path: Path | None

    def to_dict(self) -> Dict[str, Any]:
        payload = asdict(self)
        payload["samples_csv_path"] = str(self.samples_csv_path)
        payload["report_path"] = str(self.report_path)
        payload["json_path"] = str(self.json_path)
        payload["commit_log_path"] = str(self.commit_log_path) if self.commit_log_path else None
        return payload
