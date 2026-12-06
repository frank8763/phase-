"""Reproduce the saved rejection and change only the modeled step accounting."""
import hashlib
import os
import sys

from dispatch import EXP, KEY, OUT, PRIOR, ROOT, load


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name, sha in base.read(OUT / "SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == sha, name
        common = load(EXP / "v2604_vertical_stopped_native_continuation/dispatch.py")
        worker = common.bind_worker()
        modules = worker.committed.reference.modules()
        source = EXP / PRIOR.name / "signed_reference_model.py"
        model = load(source, "phase_v2679_frozen_reference_model")
        scope = PRIOR / KEY
        task = base.read(scope / "TASK.json")
        tape = scope / "REFERENCE/drive/vehicle"
        original = base.read(scope / "PREDICTION/drive/RESULT.json")["candidate"]
        assert model.CAP == 24000 and model.STOP == 2200
        replication, _ = model.qualify(worker, modules, tape, task)
        assert replication == original, (replication, original)
        assert len(original["segments"]) == 5 and original["moving_native"] == 13000
        assert all(leg["passed"] for leg in original["segments"][:-1]) and not original["segments"][-1]["reached"]
        model.CAP = 24000 + 5 * 2200
        result, schedule = model.qualify(worker, modules, tape, task)
        assert result["segments"][:4] == original["segments"][:4]
        output = OUT / "drive"
        output.mkdir()
        selected = result if result["modeled_signed_plan_admitted"] else None
        if selected is not None:
            assert len(schedule) == result["moving_native"] + 5 * 2200 <= model.CAP
            base.record.save(output / "SIGNED_REQUESTS.json", base.record.transport.encoded(schedule))
        base.record.save(output / "RESULT.json", base.record.transport.encoded({"completed": True, "layout": KEY,
            "original_reproduced": True, "original": original, "candidate": result, "selected": selected,
            "new_physical_steps": 0, "new_formal_assignments": 0}))


if __name__ == "__main__":
    main()
