"""Screen both other closed refused roots in the existing frozen interface."""
import hashlib
import importlib.util
import os
import sys

from dispatch import EXP, OUT, ROOT, SCOPES, load


def scoped(source, filename, label):
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", label + "_config")
        return load(source / filename, label)
    finally:
        sys.modules["dispatch"] = previous


def evaluate(base, manifest):
    native = EXP / "v2281_strong_common_comparison"
    planner = native / "rpccr_planner.py"
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    sys.path.insert(1, str(native))
    assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
    original = scoped(EXP / "v2758_pilot_positive_stopped_root_screen", "run.py", "phase_v2770_common_screen")
    roots = {}
    for layout, (scope, _, arm, physical_pair) in SCOPES.items():
        pair = scoped(EXP / physical_pair, "run.py", "phase_v2770_" + layout)
        static, capture, worker, environment = pair.modules()
        import policy

        task = base.read(scope / arm / "drive/RESULT.json")
        assert task["classification"] == "safety_refusal" and task["stop_native"] == 2200
        assert environment[0].OLD == native
        destination = OUT / layout
        destination.mkdir()
        original.PILOT, original.OUT = scope, destination
        result = original.screen(base, pair, static, capture, worker, environment, policy, manifest, arm)
        assert result["root_native"] == task["physical_steps"] and 0 < result["new_proposal_calls"] <= 15
        assert sys.modules["rpccr_planner"].__file__ == str(planner)
        eligible = [method for method, row in result["methods"].items() if row["eligible"]]
        censors = [method for method, row in result["methods"].items() if row["candidate_classification"] == "technical_censor"]
        roots[layout] = {"original": task, "screen": result, "eligible": eligible, "technical_censors": censors}
        base.record.save(destination / "RESULT.json", base.record.transport.encoded(roots[layout]))
    return {"roots": roots, "new_native_queries": sum(row["screen"]["new_proposal_calls"] for row in roots.values()),
            "new_vehicle_steps": 0, "new_physical_replay_steps": 0}


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, expected in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
        output = OUT / "drive"
        output.mkdir()
        try:
            value = evaluate(base, manifest)
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
            }))
            raise
        base.record.save(output / "RESULT.json", base.record.transport.encoded(value))


if __name__ == "__main__":
    main()
