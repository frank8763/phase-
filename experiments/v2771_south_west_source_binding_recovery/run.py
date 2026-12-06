"""Complete screened roots while reusing the south replies already recorded."""
import hashlib
import os
import sys

from dispatch import EXP, FAILED, OUT, ROOT, SCOPES, load


def nominal_scope():
    return load(EXP / FAILED.name / "run.py", "phase_v2771_original_runner")


def reuse_south(original, base, pair, static, capture, worker, environment, policy, manifest, label):
    methods = {"RP-CCR": "rp-ccr", "RPP": "rpp"}
    saved = FAILED / "south_positive" / label
    proposals = {method: base.read(saved / name / "PROPOSALS.json") for method, name in methods.items()}
    factory = static.live_query
    reused = set()

    def live_or_saved(driver, fixed, method, public, source, directory):
        if method not in proposals:
            return factory(driver, fixed, method, public, source, directory)
        entry = proposals[method]
        response, = entry["replies"]

        def query(plant, packet, route):
            assert method not in reused and entry["observed_native"] == packet["native_tick"] == plant.count == 6100
            reused.add(method)
            return response

        return query

    static.live_query = live_or_saved
    try:
        result = original(base, pair, static, capture, worker, environment, policy, manifest, label)
    finally:
        static.live_query = factory
    assert reused == set(methods)
    for name in (*methods.values(), "rp-ccr-axis"):
        for filename in ("CANDIDATES.jsonl", "PROPOSALS.json"):
            assert (OUT / "south_positive" / label / name / filename).read_bytes() == (saved / name / filename).read_bytes()
    result["new_proposal_calls"] -= len(reused)
    result["reused_proposal_calls"] = len(reused)
    for method in reused:
        row = result["methods"][method]
        assert row["new_queries"] == 1
        row.update(new_queries=0, reused_queries=1)
    return result


def evaluate(base, manifest):
    frozen = nominal_scope()
    frozen.OUT = OUT
    load_original = frozen.scoped

    def scope(source, filename, binding):
        module = load_original(source, filename, binding)
        if source.name != "v2758_pilot_positive_stopped_root_screen":
            return module
        original = module.screen

        def screen(*args):
            return reuse_south(original, *args) if args[-1] == SCOPES["south_positive"][2] else original(*args)

        module.screen = screen
        return module

    frozen.scoped = scope
    data = frozen.evaluate(base, manifest)
    assert data["roots"]["south_positive"]["screen"]["reused_proposal_calls"] == 2
    assert data["new_native_queries"] <= 28 and data["new_vehicle_steps"] == data["new_physical_replay_steps"] == 0
    return data


def main():
    assert sys.argv[1:] == ["saved", "screen"] and os.sched_getaffinity(0) == {2}
    assert os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    with base.locks():
        manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
        for name, expected in manifest.items():
            assert hashlib.sha256((ROOT / name).read_bytes()).hexdigest() == expected, name
        drive = OUT / "drive"
        drive.mkdir()
        try:
            result = evaluate(base, manifest)
        except Exception as error:
            base.record.save(drive / "FAILURE.json", base.record.transport.encoded({
                "error": f"{type(error).__name__}: {error}", "new_vehicle_steps": 0, "new_physical_replay_steps": 0,
            }))
            raise
        base.record.save(drive / "RESULT.json", base.record.transport.encoded(result))


if __name__ == "__main__":
    main()
