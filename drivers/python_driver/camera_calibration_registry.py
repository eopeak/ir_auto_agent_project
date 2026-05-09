from __future__ import annotations

CALIBRATION_REGISTRY = {}

# <AUTO_CALIBRATION_BEGIN>
# Agent will insert/update camera-specific calibration profiles here.
# <AUTO_CALIBRATION_END>


def get_calibration_profile(hardware_id: str) -> dict:
    try:
        return CALIBRATION_REGISTRY[hardware_id]
    except KeyError as exc:
        raise KeyError(f"No calibration profile registered for hardware_id={hardware_id}") from exc
