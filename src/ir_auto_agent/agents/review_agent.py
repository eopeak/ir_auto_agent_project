from __future__ import annotations

from typing import Any, Dict, Tuple

from ir_auto_agent.utils.logging import get_logger


class ReviewAgent:
    """Human-review gate simulation.

    Real deployment should expose metrics and key thresholds to a web UI, then wait
    for engineer approval. This template implements deterministic auto-review.
    """

    def __init__(self, cfg: Dict[str, Any]):
        self.cfg = cfg
        self.logger = get_logger(self.__class__.__name__)

    def review(self, metrics: Dict[str, float]) -> Tuple[bool, str]:
        review_cfg = self.cfg["review"]
        max_abs_limit = float(review_cfg["max_abs_error_c"])
        rmse_limit = float(review_cfg["rmse_error_c"])

        if metrics["max_abs_error_c"] > max_abs_limit:
            return False, f"max_abs_error_c {metrics['max_abs_error_c']:.4f} > {max_abs_limit:.4f}"
        if metrics["rmse_c"] > rmse_limit:
            return False, f"rmse_c {metrics['rmse_c']:.4f} > {rmse_limit:.4f}"
        self.logger.info("Review passed by configured thresholds")
        return True, "passed"
