from __future__ import annotations

from typing import Any, Dict, List

from ir_auto_agent.hardware.interfaces import CameraInterface
from ir_auto_agent.schemas import CameraInfo, TestCondition
from ir_auto_agent.utils.logging import get_logger


class TestAgent:
    """Responsible for model identification, test-case generation and basic test gating."""

    def __init__(self, cfg: Dict[str, Any], camera: CameraInterface):
        self.cfg = cfg
        self.camera = camera
        self.logger = get_logger(self.__class__.__name__)

    def identify_camera(self) -> CameraInfo:
        info = self.camera.get_camera_info()
        if info.model_name == "UNKNOWN":
            self.logger.warning("Unknown model, fallback to generic calibration profile: %s", info.hardware_id)
        else:
            self.logger.info("Camera identified: %s / %s", info.model_name, info.hardware_id)
        return info

    def generate_test_cases(self) -> List[TestCondition]:
        plan = self.cfg["test_plan"]
        cases: List[TestCondition] = []
        for temperature in plan["temperatures_c"]:
            for distance in plan["distances_m"]:
                for repeat in range(int(plan["repeats_per_condition"])):
                    cases.append(
                        TestCondition(
                            target_temperature_c=float(temperature),
                            distance_m=float(distance),
                            repeat_index=repeat,
                            frames_per_sample=int(plan["base_frames_per_sample"]),
                        )
                    )
        self.logger.info("Generated %d test cases", len(cases))
        return cases

    def should_accept_calibration(self, metrics: Dict[str, float]) -> bool:
        review = self.cfg["review"]
        return (
            metrics["max_abs_error_c"] <= float(review["max_abs_error_c"])
            and metrics["rmse_c"] <= float(review["rmse_error_c"])
        )
