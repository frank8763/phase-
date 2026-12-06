"""Use the shared audited controller entry with the registered map binding."""
import gzip
import json
from pathlib import Path
import os
import sys
from types import SimpleNamespace

import numpy as np

from dispatch import ADMISSION, EXP, METHODS, OUT, ROOT, load

sys.path.insert(0, str(EXP / "v2513_heldout_map_native_admission"))
from scene import create_vehicle


def main():
    task_id, operation = sys.argv[1:]
    task_id = task_id.replace("-", "_")
    assert task_id in {"staggered_partition", "vertical_offset_corridor"}
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert Path("/proc/self/ns/net").stat().st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    stage = load(EXP / "v2330_static_terminal_alignment/run_aligned.py")
    stage.OUT = OUT
    stage.METHODS = ("REFERENCE", *METHODS)
    if operation == "certificate":
        base = load(EXP / "v2323_global_static_pair/dispatch.py")
        with base.locks():
            expected = base.read(OUT / "SOURCE_READBACK.json")["files"]
            assert all(stage.drive.pilot.sha(ROOT / p) == h for p, h in expected.items())
            source = base.read(OUT / task_id / "CERTIFICATE_INPUTS.json")
            assert all(stage.drive.pilot.sha(ROOT / p) == h for p, h in source.items())
            certificate = load(EXP / "v2408_vertical_reference_certificate/screen.py")
            geometry = load(EXP / "v2398_vertical_refusal_diagnostic/screen.py")
            actuator = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
            grid = load(EXP / "v2400_vertical_common_grid/run.py")
            grid.aligned.fixed.OUT = OUT
            result = certificate.screen(grid, geometry, actuator, task_id, OUT)
            result["reference_gate_passed"] = not result["nominal_refusal_count"] and result["terminal_stop"]["accepted"]
            stage.drive.pilot.write(OUT / task_id / "CERTIFICATE/drive/RESULT.json", result)
        return

    aux = SimpleNamespace(OLD=stage.drive.OLD, pilot=stage.drive.pilot, create_vehicle=stage.drive.create_vehicle)
    zero = ADMISSION / task_id / "REFERENCE/drive/vehicle"
    with gzip.open(zero / "SENSORS.json.gz", "rt") as stream:
        first, = json.load(stream)
    original_state = np.load(zero / "INITIAL_STATE.npz", allow_pickle=False)["state"]
    setup = stage.paired.read(zero / "SETUP.json")

    def registered_vehicle(output, task):
        pilot = create_vehicle(aux, output, task, OUT / task_id / "PUBLIC_MAP.json")
        vehicle_setup = stage.paired.read(pilot.out / "SETUP.json")
        assert vehicle_setup["model_sha256"] == setup["model_sha256"]
        assert vehicle_setup["known"] == setup["known"]
        assert np.array_equal(pilot.initial, original_state)
        scan = pilot.scan

        def verify_first_packet():
            packet = scan()
            if pilot.count == 0:
                assert packet == first
            return packet

        pilot.scan = verify_first_packet
        return pilot

    stage.drive.create_vehicle = registered_vehicle
    create_bank = stage.bank.BankSolver.__init__

    def initialize_bank(self, nominal, vehicle, output):
        create_bank(self, nominal, vehicle, output)
        self.output.touch(exist_ok=True)

    stage.bank.BankSolver.__init__ = initialize_bank
    method, _, mode = operation.rpartition("-")
    assert method in ("REFERENCE", *METHODS) and mode in ("drive", "audit")
    sys.argv[1:] = [mode, task_id, method]
    stage.main()


if __name__ == "__main__":
    main()
