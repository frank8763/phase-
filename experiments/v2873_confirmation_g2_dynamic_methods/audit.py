"""Run the causal independent audit and verify the exact matched dynamic prefix."""

import gzip
import json
from pathlib import Path
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.audit import audit
from experiments.v2855_confirmation_offline_runtime_adapters.budget import STOP_TICKS
from experiments.v2855_confirmation_offline_runtime_adapters.mppi_seed import ENGINE_BYTES, seed_row
from experiments.v2854_confirmation_input_adapter import inputs

ANCHOR = {
    "D101": "v2872_confirmation_g2_d101_dynamic_rpccr",
    "D301": "v2878_confirmation_g2_d301_dynamic_axis",
}


def paired(drive):
    scope = drive / "vehicle"
    layout = inputs.read(scope / "SETUP.json")["case"]["layout_id"]
    anchor_drive = ROOT / "runs" / ANCHOR[layout] / "drive"
    if anchor_drive == drive:
        return
    assert inputs.read(anchor_drive / "RESULT.json")["passed"]
    source = anchor_drive / "vehicle"
    with np.load(source / "INITIAL_STATE.npz", allow_pickle=False) as a, np.load(
        scope / "INITIAL_STATE.npz", allow_pickle=False,
    ) as b:
        np.testing.assert_array_equal(a["state"], b["state"])
    with np.load(source / "NATIVE_TRACE.npz", allow_pickle=False) as a, np.load(
        scope / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as b:
        assert a.files == b.files
        for field in a.files:
            np.testing.assert_array_equal(a[field][:STOP_TICKS], b[field][:STOP_TICKS])
    for name, count in (("CONTACTS.json.gz", STOP_TICKS + 1), ("SENSORS.json.gz", STOP_TICKS // 5 + 1)):
        with gzip.open(source / name, "rt") as a, gzip.open(scope / name, "rt") as b:
            assert json.load(a)[:count] == json.load(b)[:count]
    with (drive / "COMMON_PREFIX_AUDIT.json").open("xb") as stream:
        stream.write(inputs.encode({"passed": True, "matched_probe": ANCHOR[layout],
                                    "matching_steps": STOP_TICKS, "matching_packets": STOP_TICKS // 5 + 1}))


if __name__ == "__main__":
    drive = Path(sys.argv[1])
    audit(drive)
    paired(drive)
    layout = inputs.read(drive / "vehicle/SETUP.json")["case"]["layout_id"]
    summary = inputs.read(drive / "CAPABILITY_SUMMARY.json")
    if summary["method"].endswith("-MPPI"):
        decision = inputs.read(drive / "DECISION.json")
        if decision.get("proposal") is not None:
            proposal = decision["proposal"]
            assert proposal["seed"] == {**seed_row(layout), "engine_bytes": ENGINE_BYTES,
                                        "seeded_before_constructor": True}
            assert proposal["coherent_interposition"] and proposal["readonly_runs"]
            assert proposal["solver_calls"] == 1
