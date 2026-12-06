"""Run zero-state binding or qualify a saved zero-state signed reference."""
import hashlib
import os
import sys

from dispatch import EXP, OUT, ROOT, load
from signed_reference_model import qualify


def main():
    label, operation = sys.argv[1:]
    key = label.replace("-", "_")
    if operation == "measure":
        source = EXP / "v2513_heldout_map_native_admission"
        sys.path.insert(0, str(source))
        wrapper = load(source / "run.py", "phase_v2674_frozen_admission")
        wrapper.OUT = OUT
        wrapper.main()
        return
    assert operation == "screen" and os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py", "phase_v2674_common_boundary")
    scope = OUT / key
    with base.locks():
        for proof in (OUT / "SOURCE_READBACK.json", scope / "ZERO_INPUTS.json"):
            for name, expected in base.read(proof)["files"].items():
                assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
        common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py", "phase_v2674_frozen_worker")
        worker = common.bind_worker()
        modules = worker.committed.reference.modules()
        output = scope / "PREDICTION/drive"
        output.mkdir(parents=True)
        task = base.read(scope / "TASK.json")
        result, requests = qualify(worker, modules, scope / "REFERENCE/drive/vehicle", task)
        selected = None
        if result["modeled_signed_plan_admitted"]:
            selected = result
            base.record.save(output / "SIGNED_REQUESTS.json", base.record.transport.encoded(requests))
        base.record.save(output / "RESULT.json", base.record.transport.encoded({
            "completed": True, "layout": key, "candidate": result, "selected": selected,
            "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
