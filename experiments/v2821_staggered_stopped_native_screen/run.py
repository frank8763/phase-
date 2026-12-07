"""Reuse the frozen native screen at the two archived V2813 stops."""
import hashlib
import importlib.util
import os
import sys
from types import SimpleNamespace

from dispatch import EXP, GRID, OUT, ROOT, ROOTS, SOURCE, ZERO, load


def scoped(folder, name):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(folder / "dispatch.py", name + "_inputs")
        return load(folder / "run.py", name)
    finally:
        sys.modules["dispatch"] = previous


def screen(base, key, tick, manifest, drive):
    solver = EXP / "v2281_strong_common_comparison"
    planner = solver / "rpccr_planner.py"
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    sys.path.insert(1, str(solver))
    assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
    pair = scoped(EXP / "v2719_north_mid_commitment", "phase_v2821_matched_native")
    pair.ZERO, pair.STRIP = ZERO, (1.63, 2.27)
    static, capture, worker, environment = pair.modules()
    static.GRID = GRID
    assert capture.DURATIONS == (2100, 1600, 800, 400, 160, 80, 5)
    import policy

    native = scoped(EXP / "v2758_pilot_positive_stopped_root_screen", "phase_v2821_native_entry")
    native.PILOT, native.OUT = SOURCE, drive
    original = SOURCE / key / "drive/RESULT.json"

    def read(path):
        record = base.read(path)
        if path == original:
            assert record["condition"] == key and record["physical_steps"] == tick
            return {**record, "phase": key}
        return record

    result = native.screen(SimpleNamespace(read=read, record=base.record), pair, static, capture, worker,
                           environment, policy, manifest, key)
    assert result["root_native"] == tick
    assert result["methods"]["RP-CCR-AXIS"]["new_queries"] == 0
    assert sys.modules["rpccr_planner"].__file__ == str(planner)
    return result


def main():
    phase, operation = sys.argv[1:]
    assert operation == "capture" and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    key, tick = ROOTS[phase]
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, digest in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        drive = OUT / phase / "drive"
        drive.mkdir(parents=True)
        try:
            result = screen(base, key, tick, manifest, drive)
            base.record.save(drive / "RESULT.json", base.record.transport.encoded({
                "phase": phase, "root": result, "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
                "new_formal_assignments": 0, "new_navigation_assignments": 0,
            }))
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0,
            }))
            raise


if __name__ == "__main__":
    main()
