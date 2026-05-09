from __future__ import annotations

import argparse
from pathlib import Path

from ir_auto_agent.orchestrator import CalibrationOrchestrator
from ir_auto_agent.utils.io import load_yaml


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Infrared camera auto calibration Agent system")
    parser.add_argument(
        "--config",
        default="configs/settings.yaml",
        help="Path to YAML config file.",
    )
    parser.add_argument(
        "--camera-id",
        default=None,
        help="Optional hardware id override for mock camera.",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Run pipeline but skip driver code update.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    cfg = load_yaml(Path(args.config))
    orchestrator = CalibrationOrchestrator(cfg, camera_id_override=args.camera_id)
    result = orchestrator.run(dry_run=args.dry_run)

    print("\n=== Calibration finished ===")
    print(f"Camera model: {result.camera_info.model_name}")
    print(f"Hardware ID : {result.camera_info.hardware_id}")
    print(f"RMSE        : {result.metrics['rmse_c']:.4f} °C")
    print(f"Max abs err : {result.metrics['max_abs_error_c']:.4f} °C")
    print(f"Report      : {result.report_path}")
    print(f"JSON        : {result.json_path}")


if __name__ == "__main__":
    main()
