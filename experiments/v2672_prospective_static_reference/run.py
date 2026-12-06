"""Bind the original static admission and reference to this wave's inputs."""
import gzip
import hashlib
import json
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import EXP, OUT, ROOT, load


def main():
    label, operation = sys.argv[1:]
    key = label.replace("-", "_")
    source = EXP / "v2513_heldout_map_native_admission"
    sys.path.insert(0, str(source))
    if operation == "measure":
        wrapper = load(source / "run.py", "phase_v2672_frozen_native_admission")
        wrapper.OUT = OUT / "admission"
        wrapper.main()
        return
    assert operation == "reference"
    admitted = json.loads((OUT / key / "REFERENCE_INPUTS.json").read_text())
    for name, sha in admitted["files"].items():
        assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
    stage = load(EXP / "v2330_static_terminal_alignment/run_aligned.py", "phase_v2672_frozen_reference")
    stage.OUT = OUT
    zero = OUT / "admission" / key / "REFERENCE/drive/vehicle"
    with gzip.open(zero / "SENSORS.json.gz", "rt") as stream:
        first, = json.load(stream)
    with np.load(zero / "INITIAL_STATE.npz", allow_pickle=False) as array:
        initial = array["state"]
    expected = json.loads((zero / "SETUP.json").read_text())
    scene = load(source / "scene.py", "phase_v2672_frozen_scene")
    context = SimpleNamespace(OLD=stage.drive.OLD, pilot=stage.drive.pilot, create_vehicle=stage.drive.create_vehicle)

    def create(output, task):
        vehicle = scene.create_vehicle(context, output, task, OUT / key / "PUBLIC_MAP.json")
        actual = json.loads((vehicle.out / "SETUP.json").read_text())
        assert actual["known"] == expected["known"] and actual["model_sha256"] == expected["model_sha256"]
        assert np.array_equal(vehicle.initial, initial)
        scan = vehicle.scan

        def checked_scan():
            packet = scan()
            if vehicle.count == 0:
                assert packet == first
            return packet

        vehicle.scan = checked_scan
        return vehicle

    stage.drive.create_vehicle = create
    sys.argv[1:] = ["drive", key, "REFERENCE"]
    stage.main()


if __name__ == "__main__":
    main()
