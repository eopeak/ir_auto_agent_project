from pathlib import Path

from ir_auto_agent.orchestrator import CalibrationOrchestrator
from ir_auto_agent.utils.io import load_yaml


def test_demo_pipeline_dry_run(tmp_path):
    cfg = load_yaml(Path("configs/settings.yaml"))
    cfg["project"]["output_dir"] = str(tmp_path / "outputs")
    cfg["test_plan"]["temperatures_c"] = [30, 40, 50]
    cfg["test_plan"]["distances_m"] = [0.5, 1.0]
    cfg["test_plan"]["repeats_per_condition"] = 2
    cfg["review"]["max_abs_error_c"] = 2.0
    cfg["review"]["rmse_error_c"] = 1.0

    result = CalibrationOrchestrator(cfg, camera_id_override="IR-FUJI-A640-TEST").run(dry_run=True)
    assert result.samples_csv_path.exists()
    assert result.report_path.exists()
    assert result.json_path.exists()
    assert result.metrics["valid_sample_count"] >= 8
