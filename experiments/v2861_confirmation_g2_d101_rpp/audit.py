"""Check the common stationary prefix against the first audited D101 probe."""

import gzip
import json
from pathlib import Path
import runpy
import sys

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
PRIOR = ROOT / "runs/v2860_confirmation_g2_first_probe/drive"


def zipped(path):
    with gzip.open(path, "rt") as stream:
        return json.load(stream)


def main(drive):
    first, current = PRIOR / "vehicle", drive / "vehicle"
    with np.load(first / "INITIAL_STATE.npz", allow_pickle=False) as a, np.load(
        current / "INITIAL_STATE.npz", allow_pickle=False,
    ) as b:
        assert np.array_equal(a["state"], b["state"])
    with np.load(first / "NATIVE_TRACE.npz", allow_pickle=False) as a, np.load(
        current / "NATIVE_TRACE.npz", allow_pickle=False,
    ) as b:
        assert a.files == b.files
        assert all(np.array_equal(a[name][:2200], b[name][:2200]) for name in a.files)
    assert zipped(first / "CONTACTS.json.gz")[:2201] == zipped(current / "CONTACTS.json.gz")[:2201]
    assert zipped(first / "SENSORS.json.gz")[:441] == zipped(current / "SENSORS.json.gz")[:441]
    entry = ROOT / "experiments/v2860_confirmation_g2_first_probe"
    sys.path.insert(0, str(entry))
    runpy.run_path(str(entry / "audit.py"), run_name="__main__")
    with (drive / "COMMON_PREFIX_AUDIT.json").open("x") as stream:
        json.dump({"passed": True, "matching_steps": 2200, "matching_packets": 441}, stream, indent=2)
        stream.write("\n")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
