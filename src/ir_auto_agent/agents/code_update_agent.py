from __future__ import annotations

import json
import re
import shutil
import subprocess
from datetime import datetime
from pathlib import Path
from typing import Any, Dict

from ir_auto_agent.schemas import CameraInfo
from ir_auto_agent.utils.io import ensure_dir, read_text, write_text
from ir_auto_agent.utils.logging import get_logger


CPP_BLOCK_START = "// <AUTO_CALIBRATION_BEGIN>"
CPP_BLOCK_END = "// <AUTO_CALIBRATION_END>"
PY_BLOCK_START = "# <AUTO_CALIBRATION_BEGIN>"
PY_BLOCK_END = "# <AUTO_CALIBRATION_END>"


class CodeUpdateAgent:
    """Update driver-side calibration registries.

    The default implementation is deterministic and safe. Optional Claude Code
    integration is limited to auxiliary generation and should still be reviewed.
    """

    def __init__(self, cfg: Dict[str, Any]):
        self.cfg = cfg
        self.logger = get_logger(self.__class__.__name__)

    def update(
        self,
        camera_info: CameraInfo,
        coefficients: Dict[str, float],
        fov_correction_matrix: list[list[float]],
        report_path: Path,
        json_path: Path,
        dry_run: bool = False,
    ) -> Path | None:
        if dry_run:
            self.logger.info("Dry-run enabled: skip code update")
            return None

        code_cfg = self.cfg["code_update"]
        cpp_path = Path(code_cfg["cpp_registry"])
        py_path = Path(code_cfg["python_registry"])

        cpp_content = self._render_cpp_entry(camera_info, coefficients, fov_correction_matrix, json_path)
        py_content = self._render_python_entry(camera_info, coefficients, fov_correction_matrix, json_path)

        self._replace_block(cpp_path, CPP_BLOCK_START, CPP_BLOCK_END, cpp_content)
        self._replace_block(py_path, PY_BLOCK_START, PY_BLOCK_END, py_content)

        if bool(code_cfg.get("use_claude_code", False)):
            self._maybe_run_claude_code(camera_info, json_path)

        commit_log = self._write_commit_log(camera_info, coefficients, report_path, json_path)
        self.logger.info("Driver registry updated. Commit log: %s", commit_log)
        return commit_log

    @staticmethod
    def _replace_block(path: Path, start: str, end: str, block_content: str) -> None:
        if not path.exists():
            raise FileNotFoundError(f"Registry file not found: {path}")
        original = read_text(path)
        pattern = re.compile(re.escape(start) + r".*?" + re.escape(end), flags=re.S)
        replacement = f"{start}\n{block_content}\n{end}"
        if not pattern.search(original):
            raise ValueError(f"Auto calibration block not found in {path}")
        write_text(path, pattern.sub(replacement, original))

    @staticmethod
    def _render_cpp_entry(
        camera_info: CameraInfo,
        coefficients: Dict[str, float],
        fov: list[list[float]],
        json_path: Path,
    ) -> str:
        coef_items = ",\n        ".join([f'{{"{k}", {v:.10f}}}' for k, v in coefficients.items()])
        matrix_rows = ",\n        ".join(
            "{" + ", ".join(f"{v:.10f}" for v in row) + "}" for row in fov
        )
        return (
            f'    registry["{camera_info.hardware_id}"] = CalibrationProfile{{\n'
            f'        .model_name = "{camera_info.model_name}",\n'
            f'        .emissivity = {camera_info.emissivity:.6f},\n'
            f'        .focal_length_mm = {camera_info.focal_length_mm:.6f},\n'
            f'        .coefficients = {{{{\n'
            f'        {coef_items}\n'
            f'        }}}},\n'
            f'        .fov_correction_matrix = {{{{\n'
            f'        {matrix_rows}\n'
            f'        }}}},\n'
            f'        .calibration_json = "{json_path.as_posix()}"\n'
            f'    }}}};'
        )

    @staticmethod
    def _render_python_entry(
        camera_info: CameraInfo,
        coefficients: Dict[str, float],
        fov: list[list[float]],
        json_path: Path,
    ) -> str:
        payload = {
            "model_name": camera_info.model_name,
            "emissivity": camera_info.emissivity,
            "focal_length_mm": camera_info.focal_length_mm,
            "coefficients": coefficients,
            "fov_correction_matrix": fov,
            "calibration_json": json_path.as_posix(),
        }
        return f'CALIBRATION_REGISTRY["{camera_info.hardware_id}"] = {json.dumps(payload, ensure_ascii=False, indent=4)}'

    def _maybe_run_claude_code(self, camera_info: CameraInfo, json_path: Path) -> None:
        claude_bin = shutil.which("claude")
        if not claude_bin:
            self.logger.warning("Claude Code CLI not found. Skip optional Claude Code step.")
            return
        prompt = (
            "Review this calibration update and suggest tests only. "
            f"Camera={camera_info.hardware_id}, calibration={json_path}"
        )
        try:
            subprocess.run([claude_bin, "-p", prompt], check=False, timeout=60)
        except Exception as exc:  # pragma: no cover
            self.logger.warning("Claude Code optional step failed: %s", exc)

    def _write_commit_log(
        self,
        camera_info: CameraInfo,
        coefficients: Dict[str, float],
        report_path: Path,
        json_path: Path,
    ) -> Path:
        commit_dir = ensure_dir(Path(self.cfg["project"]["output_dir"]) / "commits")
        path = commit_dir / f"commit_{camera_info.model_name}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.md"
        content = f"""# Calibration Commit Record

- Time: {datetime.now().isoformat(timespec='seconds')}
- Camera model: {camera_info.model_name}
- Hardware ID: {camera_info.hardware_id}
- Calibration JSON: {json_path}
- Report: {report_path}
- Updated coefficients: {len(coefficients)} fields

## Suggested commit message

```text
calibration: update {camera_info.model_name} profile for {camera_info.hardware_id}

- update temperature compensation coefficients
- update FOV correction matrix
- link calibration report: {report_path}
```
"""
        write_text(path, content)
        return path
