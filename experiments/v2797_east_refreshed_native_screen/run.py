"""Run the unused native frontends on the independently audited east root."""
import hashlib
import importlib.util
import os
import sys

from dispatch import EXP, OUT, PRIOR, ROOT, load


def screen(base, manifest, output):
    previous = sys.modules["dispatch"]
    try:
        source = EXP / PRIOR.name
        sys.modules["dispatch"] = load(source / "dispatch.py", "sealed_east_refresh_config")
        fixture = load(source / "run.py", "sealed_east_refresh_fixture")
    finally:
        sys.modules["dispatch"] = previous
    pair = fixture.comparison()
    static, capture, worker, environment = pair.modules()
    import policy

    planner = environment[0].OLD / "rpccr_planner.py"
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
    entry = fixture.scoped(EXP / "v2758_pilot_positive_stopped_root_screen", "east_saved_native_screen")
    entry.PILOT, entry.OUT = PRIOR, output
    result = entry.screen(base, pair, static, capture, worker, environment, policy, manifest, "")
    assert result["root_native"] == 8255 and set(result["methods"]) == {"RP-CCR", "RP-CCR-AXIS", "RPP", "DWA", "MPPI"}
    base.record.save(output / "RESULT.json", base.record.transport.encoded({
        "root": result, "new_proposal_calls": result["new_proposal_calls"], "new_vehicle_steps": 0,
        "new_physical_replay_steps": 0, "new_formal_assignments": 0,
    }))


if __name__ == "__main__":
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, digest in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == digest, name
        sys.path.insert(1, str(EXP / "v2281_strong_common_comparison"))
        output = OUT / "drive"
        output.mkdir()
        try:
            screen(base, manifest, output)
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0,
            }))
            raise
