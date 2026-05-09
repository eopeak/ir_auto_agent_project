from __future__ import annotations

from pathlib import Path
from typing import Any, Dict

from ir_auto_agent.agents import AcquisitionAgent, CodeUpdateAgent, FittingAgent, ReviewAgent, TestAgent
from ir_auto_agent.hardware.mock_devices import MockBlackbody, MockCamera, MockMotionStage
from ir_auto_agent.schemas import CalibrationResult
from ir_auto_agent.utils.logging import get_logger


class CalibrationOrchestrator:
    def __init__(self, cfg: Dict[str, Any], camera_id_override: str | None = None):
        self.cfg = cfg
        self.logger = get_logger(self.__class__.__name__)

        camera_defaults = cfg.get("camera_defaults", {})
        self.camera = MockCamera(
            hardware_id=camera_id_override,
            emissivity=float(camera_defaults.get("emissivity", 0.98)),
            focal_length_mm=float(camera_defaults.get("focal_length_mm", 6.0)),
        )
        self.blackbody = MockBlackbody(
            ambient_temperature_c=float(camera_defaults.get("ambient_temperature_c", 24.0))
        )
        self.motion_stage = MockMotionStage()

        self.test_agent = TestAgent(cfg, self.camera)
        self.acquisition_agent = AcquisitionAgent(cfg, self.camera, self.blackbody, self.motion_stage)
        self.fitting_agent = FittingAgent(cfg)
        self.review_agent = ReviewAgent(cfg)
        self.code_update_agent = CodeUpdateAgent(cfg)

    def run(self, dry_run: bool = False) -> CalibrationResult:
        camera_info = self.test_agent.identify_camera()
        conditions = self.test_agent.generate_test_cases()
        samples = self.acquisition_agent.collect_all(camera_info, conditions)

        df, coefficients, fov_matrix, metrics, csv_path, json_path, report_path = self.fitting_agent.fit_and_export(
            camera_info, samples
        )
        review_passed, reason = self.review_agent.review(metrics)
        self.logger.info("Review result: %s (%s)", review_passed, reason)

        # Regenerate report JSON with final review status if manual/auto gate changes state.
        if not review_passed:
            self.logger.warning("Calibration did not pass review. Skip code update.")
            commit_log = None
        else:
            commit_log = self.code_update_agent.update(
                camera_info=camera_info,
                coefficients=coefficients,
                fov_correction_matrix=fov_matrix,
                report_path=report_path,
                json_path=json_path,
                dry_run=dry_run,
            )

        return CalibrationResult(
            camera_info=camera_info,
            coefficients=coefficients,
            fov_correction_matrix=fov_matrix,
            metrics=metrics,
            review_passed=review_passed,
            samples_csv_path=Path(csv_path),
            report_path=Path(report_path),
            json_path=Path(json_path),
            commit_log_path=Path(commit_log) if commit_log else None,
        )
