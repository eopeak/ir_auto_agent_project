from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Tuple

import pandas as pd
from jinja2 import Template

from ir_auto_agent.models.temperature_model import TemperatureCompensationModel, estimate_fov_correction_matrix
from ir_auto_agent.schemas import CameraInfo, SampleRecord
from ir_auto_agent.utils.io import ensure_dir, save_json, write_text
from ir_auto_agent.utils.logging import get_logger


REPORT_TEMPLATE = """
# 红外测温相机自动标定报告

## 1. 基本信息

| 字段 | 内容 |
|---|---|
| 硬件 ID | {{ camera.hardware_id }} |
| 厂商 | {{ camera.vendor }} |
| 型号 | {{ camera.model_name }} |
| 分辨率 | {{ camera.sensor_width }} × {{ camera.sensor_height }} |
| 焦距 | {{ camera.focal_length_mm }} mm |
| 发射率 | {{ camera.emissivity }} |
| 固件版本 | {{ camera.firmware_version }} |
| 生成时间 | {{ generated_at }} |

## 2. 数据质量

| 指标 | 数值 |
|---|---:|
| 有效样本数 | {{ metrics.valid_sample_count }} |
| 无效样本数 | {{ metrics.invalid_sample_count }} |
| MAE | {{ "%.4f"|format(metrics.mae_c) }} °C |
| RMSE | {{ "%.4f"|format(metrics.rmse_c) }} °C |
| 最大绝对误差 | {{ "%.4f"|format(metrics.max_abs_error_c) }} °C |
| R² | {{ "%.4f"|format(metrics.r2) }} |

## 3. 温度补偿系数

```json
{{ coefficients_json }}
```

## 4. 视场角校正矩阵

```json
{{ fov_matrix_json }}
```

## 5. 审核建议

{% if review_passed %}
自动审核结论：通过。当前标定结果满足配置文件中的误差阈值要求。
{% else %}
自动审核结论：未通过。建议检查黑体稳定性、距离控制、相机预热时间、异常样本分布，并重新采样。
{% endif %}
"""


class FittingAgent:
    def __init__(self, cfg: Dict[str, Any]):
        self.cfg = cfg
        self.logger = get_logger(self.__class__.__name__)

    def fit_and_export(
        self,
        camera_info: CameraInfo,
        samples: List[SampleRecord],
        review_passed: bool | None = None,
    ) -> Tuple[pd.DataFrame, Dict[str, float], list[list[float]], Dict[str, float], Path, Path, Path]:
        output_dir = Path(self.cfg["project"]["output_dir"])
        raw_dir = ensure_dir(output_dir / "raw_samples")
        cal_dir = ensure_dir(output_dir / "calibration")
        report_dir = ensure_dir(output_dir / "reports")

        df = pd.DataFrame([s.to_dict() for s in samples])
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        stem = f"{camera_info.model_name}_{camera_info.hardware_id}_{timestamp}".replace("/", "_")
        csv_path = raw_dir / f"{stem}.csv"
        df.to_csv(csv_path, index=False, encoding="utf-8-sig")

        model_cfg = self.cfg.get("model", {})
        model = TemperatureCompensationModel(
            random_state=int(model_cfg.get("random_state", 42)),
            test_size=float(model_cfg.get("test_size", 0.25)),
        )
        coefficients, metrics, diagnostics = model.fit(df)
        fov_matrix = estimate_fov_correction_matrix(df)

        if review_passed is None:
            review_cfg = self.cfg["review"]
            review_passed = bool(
                metrics["max_abs_error_c"] <= float(review_cfg["max_abs_error_c"])
                and metrics["rmse_c"] <= float(review_cfg["rmse_error_c"])
            )

        json_path = cal_dir / f"{stem}.json"
        payload = {
            "camera": camera_info.__dict__,
            "coefficients": coefficients,
            "fov_correction_matrix": fov_matrix,
            "metrics": metrics,
            "review_passed": review_passed,
            "samples_csv_path": str(csv_path),
        }
        save_json(json_path, payload)

        diagnostics_path = cal_dir / f"{stem}_diagnostics.csv"
        diagnostics.to_csv(diagnostics_path, index=False, encoding="utf-8-sig")

        report_path = report_dir / f"{stem}.md"
        self._write_report(report_path, camera_info, coefficients, fov_matrix, metrics, review_passed)
        self.logger.info("Calibration artifacts exported: %s", report_path)

        return df, coefficients, fov_matrix, metrics, csv_path, json_path, report_path

    @staticmethod
    def _write_report(
        path: Path,
        camera: CameraInfo,
        coefficients: Dict[str, float],
        fov_matrix: list[list[float]],
        metrics: Dict[str, float],
        review_passed: bool,
    ) -> None:
        import json

        template = Template(REPORT_TEMPLATE)
        content = template.render(
            camera=camera,
            generated_at=datetime.now().isoformat(timespec="seconds"),
            coefficients_json=json.dumps(coefficients, ensure_ascii=False, indent=2),
            fov_matrix_json=json.dumps(fov_matrix, ensure_ascii=False, indent=2),
            metrics=metrics,
            review_passed=review_passed,
        )
        write_text(path, content)
