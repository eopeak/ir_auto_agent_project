from __future__ import annotations

from dataclasses import replace
from typing import Any, Dict, List, Tuple

import numpy as np

from ir_auto_agent.hardware.interfaces import BlackbodyInterface, CameraInterface, MotionStageInterface
from ir_auto_agent.schemas import CameraInfo, SampleRecord, TestCondition
from ir_auto_agent.utils.logging import get_logger


class AcquisitionAgent:
    """VLA-like acquisition agent.

    In production, this agent can be connected to vision localization, natural-language
    task planning and robot/motion actions. Here, it performs the same control loop
    through hardware interfaces.
    """

    def __init__(
        self,
        cfg: Dict[str, Any],
        camera: CameraInterface,
        blackbody: BlackbodyInterface,
        motion_stage: MotionStageInterface,
    ):
        self.cfg = cfg
        self.camera = camera
        self.blackbody = blackbody
        self.motion_stage = motion_stage
        self.logger = get_logger(self.__class__.__name__)

    def collect_all(self, camera_info: CameraInfo, conditions: List[TestCondition]) -> List[SampleRecord]:
        samples: List[SampleRecord] = []
        for idx, condition in enumerate(conditions, start=1):
            sample = self.collect_condition(camera_info, condition)
            samples.append(sample)
            self.logger.info(
                "[%d/%d] T=%.1f°C D=%.2fm valid=%s raw_mean=%.3f std=%.3f",
                idx,
                len(conditions),
                condition.target_temperature_c,
                condition.distance_m,
                sample.is_valid,
                sample.raw_mean_c,
                sample.raw_std_c,
            )
        return samples

    def collect_condition(self, camera_info: CameraInfo, condition: TestCondition) -> SampleRecord:
        max_retry = int(self.cfg["test_plan"]["max_retry_per_condition"])
        current_condition = condition
        last_sample: SampleRecord | None = None

        for attempt in range(max_retry + 1):
            self.blackbody.set_temperature(current_condition.target_temperature_c)
            self.blackbody.wait_until_stable()
            self.motion_stage.move_to_distance(current_condition.distance_m)
            offset_xy = self.motion_stage.align_target_to_fov_center()
            self.camera.set_focus_compensation(current_condition.distance_m)

            sample = self._sample_once(camera_info, current_condition, offset_xy)
            if sample.is_valid:
                return sample

            last_sample = sample
            current_condition = self._adjust_sampling_strategy(current_condition, attempt, sample.invalid_reason)

        assert last_sample is not None
        return last_sample

    def _sample_once(
        self,
        camera_info: CameraInfo,
        condition: TestCondition,
        offset_xy: Tuple[float, float],
    ) -> SampleRecord:
        frames = []
        for _ in range(condition.frames_per_sample):
            frame = self.camera.capture_radiometric_frame(
                target_temperature_c=condition.target_temperature_c,
                distance_m=condition.distance_m,
            )
            roi = self._extract_center_roi(frame, offset_xy)
            frames.append(float(np.mean(roi)))

        arr = np.asarray(frames, dtype=float)
        raw_mean = float(np.mean(arr))
        raw_std = float(np.std(arr))
        drift = float(abs(arr[-1] - arr[0])) if len(arr) >= 2 else 0.0
        is_valid, reason = self._validate(raw_std, drift)
        bb_temperature = self.blackbody.read_temperature()

        return SampleRecord(
            hardware_id=camera_info.hardware_id,
            model_name=camera_info.model_name,
            target_temperature_c=bb_temperature,
            distance_m=condition.distance_m,
            repeat_index=condition.repeat_index,
            frames_per_sample=condition.frames_per_sample,
            raw_mean_c=raw_mean,
            raw_std_c=raw_std,
            raw_min_c=float(np.min(arr)),
            raw_max_c=float(np.max(arr)),
            ambient_temperature_c=float(self.cfg["camera_defaults"]["ambient_temperature_c"]),
            focal_length_mm=camera_info.focal_length_mm,
            emissivity=camera_info.emissivity,
            is_valid=is_valid,
            invalid_reason=reason,
        )

    @staticmethod
    def _extract_center_roi(frame: np.ndarray, offset_xy: Tuple[float, float]) -> np.ndarray:
        h, w = frame.shape
        cx = int(w * (0.5 + offset_xy[0] * 0.2))
        cy = int(h * (0.5 + offset_xy[1] * 0.2))
        half_w = max(8, int(w * 0.08))
        half_h = max(8, int(h * 0.08))
        return frame[max(0, cy - half_h) : min(h, cy + half_h), max(0, cx - half_w) : min(w, cx + half_w)]

    def _validate(self, raw_std: float, drift: float) -> Tuple[bool, str]:
        q = self.cfg["quality"]
        if raw_std > float(q["max_frame_std_c"]):
            return False, f"frame_std_too_high:{raw_std:.4f}"
        if drift > float(q["max_drift_c"]):
            return False, f"drift_too_high:{drift:.4f}"
        return True, ""

    @staticmethod
    def _adjust_sampling_strategy(condition: TestCondition, attempt: int, reason: str) -> TestCondition:
        # Long-chain reasoning simplified as deterministic policy:
        # if unstable, increase temporal averaging window for next attempt.
        multiplier = 2 if "std" in reason or "drift" in reason else 1
        new_frames = condition.frames_per_sample + multiplier * (attempt + 1) * 8
        return replace(condition, frames_per_sample=new_frames)
