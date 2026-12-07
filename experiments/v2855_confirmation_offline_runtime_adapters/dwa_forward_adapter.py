"""Forward-only DWA adapter for the registered V2852 proposal contract."""

from pathlib import Path
import hashlib
import json


ROOT = Path(__file__).resolve().parents[2]
CONFIG = ROOT / "runs/v2294_aligned_curvature/DWA_CONFIG.json"


def call(candidate, driver, view, task, manifest):
    config = json.loads(CONFIG.read_bytes())
    if config["min_speed"] != 0. or config["maximum_curvature"] != 1 / 1.32:
        raise ValueError("DWA forward contract changed")
    # The old shared live_query passes signed=True. This adapter is the
    # frozen V2852 path and explicitly passes signed=False.
    result = candidate.dwa(driver, view, task, manifest, False)
    if result.get("status") != 0:
        return result
    command = result.get("command")
    if (not isinstance(command, list) or len(command) != 2
            or not (0.005 <= command[0] <= .1)
            or abs(command[1]) > command[0] / 1.32 + 1e-8):
        raise ValueError("DWA returned outside the common forward domain")
    return result


def source_contract():
    return {
        "config_path": str(CONFIG.relative_to(ROOT)),
        "config_sha256": hashlib.sha256(CONFIG.read_bytes()).hexdigest(),
        "signed_argument": False,
        "native_input_authority": False,
        "common_forward_domain": {"min_speed": .005, "max_speed": .1, "max_curvature_m_inv": 1 / 1.32},
    }
