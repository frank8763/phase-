"""Reconstruct the complete south screen and run the unused west screen."""
import hashlib
import importlib
import os
import sys

from dispatch import EXP, OUT, PREVIOUS, ROOT, SCOPES, load


METHODS = {"RP-CCR": "rp-ccr", "RPP": "rpp", "DWA": "dwa", "MPPI": "mppi"}


def south_screen(screen, base, pair, static, capture, worker, environment, policy, manifest, arm, output):
    saved = PREVIOUS / "south_positive" / arm
    recorded = {name: base.read(saved / label / "PROPOSALS.json") for name, label in METHODS.items()}
    remaining = {name: iter(entry["replies"]) for name, entry in recorded.items()}
    factory = static.live_query

    def replay_factory(driver, fixed, method, public, source, directory):
        def query(plant, packet, route):
            assert plant.count == packet["native_tick"] == recorded[method]["observed_native"] == 6100
            return next(remaining[method])
        return query

    static.live_query = replay_factory
    try:
        result = screen(base, pair, static, capture, worker, environment, policy, manifest, arm)
    finally:
        static.live_query = factory
    assert all(next(iterator, None) is None for iterator in remaining.values())
    for label in (*METHODS.values(), "rp-ccr-axis"):
        for filename in ("CANDIDATES.jsonl", "PROPOSALS.json"):
            assert (output / arm / label / filename).read_bytes() == (saved / label / filename).read_bytes()
    result["reused_proposal_calls"] = result["new_proposal_calls"]
    result["new_proposal_calls"] = 0
    for name in METHODS:
        method = result["methods"][name]
        assert method["new_queries"] == len(recorded[name]["replies"])
        method.update(reused_queries=method["new_queries"], new_queries=0)
    return result


def evaluate(base, manifest):
    planner_dir = EXP / "v2281_strong_common_comparison"
    planner = planner_dir / "rpccr_planner.py"
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    sys.path.insert(1, str(planner_dir))
    assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
    native = importlib.import_module("rpccr_planner")
    assert native.__file__ == str(planner)

    nominal = load(EXP / "v2770_south_west_stopped_root_qualification/run.py", "phase_v2772_original_screen_config")
    screen = nominal.scoped(EXP / "v2758_pilot_positive_stopped_root_screen", "run.py", "phase_v2772_original_screen")
    roots = {}
    for layout, (scope, _, arm, pair_name) in SCOPES.items():
        pair = nominal.scoped(EXP / pair_name, "run.py", "phase_v2772_" + layout)
        static, capture, worker, environment = pair.modules()
        import policy

        before = base.read(scope / arm / "drive/RESULT.json")
        assert before["classification"] == "safety_refusal" and before["stop_native"] == 2200
        output = OUT / layout
        output.mkdir()
        screen.PILOT, screen.OUT = scope, output
        if layout == "south_positive":
            result = south_screen(screen.screen, base, pair, static, capture, worker, environment, policy, manifest, arm, output)
        else:
            result = screen.screen(base, pair, static, capture, worker, environment, policy, manifest, arm)
            assert 0 < result["new_proposal_calls"] <= 15
        assert result["root_native"] == before["physical_steps"]
        roots[layout] = {
            "root_native": result["root_native"], "original": before, "screen": result,
            "eligible": [name for name, v in result["methods"].items() if v["eligible"]],
            "technical_censors": [name for name, v in result["methods"].items() if v["candidate_classification"] == "technical_censor"],
        }
        base.record.save(output / "RESULT.json", base.record.transport.encoded(roots[layout]))
    assert roots["south_positive"]["screen"]["reused_proposal_calls"] == 15
    return {"roots": roots, "new_native_queries": roots["west_negative"]["screen"]["new_proposal_calls"],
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
            result = evaluate(base, manifest)
        except Exception as error:
            base.record.save(output / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
            }))
            raise
        base.record.save(output / "RESULT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    main()
