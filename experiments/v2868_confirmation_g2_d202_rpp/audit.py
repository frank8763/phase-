"""Verify the D202 stationary prefix independently of the candidate."""

import gzip
import json
from pathlib import Path
import runpy
import sys

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
PRIOR = ROOT / "runs/v2866_confirmation_g2_d202_dwa/drive/vehicle"


def compare(drive):
    now = drive / "vehicle"
    with np.load(PRIOR / "INITIAL_STATE.npz", allow_pickle=False) as a, np.load(
        now / "INITIAL_STATE.npz", allow_pickle=False,
    ) as b:
        assert np.array_equal(a["state"], b["state"])
    with np.load(PRIOR / "NATIVE_TRACE.npz", allow_pickle=False) as a, np.load(
        now / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as b:
        assert a.files == b.files
        assert all(np.array_equal(a[key][:2200], b[key][:2200]) for key in a.files)
    for name, count in (("CONTACTS.json.gz", 2201), ("SENSORS.json.gz", 441)):
        with gzip.open(PRIOR / name, "rt") as a, gzip.open(now / name, "rt") as b:
            assert json.load(a)[:count] == json.load(b)[:count]
    runpy.run_path(str(ROOT / "experiments/v2866_confirmation_g2_d202_dwa/audit.py"), run_name="__main__")
    with (drive / "COMMON_PREFIX_AUDIT.json").open("x") as stream:
        json.dump({"passed": True, "matching_steps": 2200, "matching_packets": 441}, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    compare(Path(sys.argv[1]))
