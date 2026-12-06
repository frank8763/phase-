"""Reuse the frozen north runner and bind its first decision to V2765."""
import hashlib
import importlib.util
import sys

from dispatch import ANCHORS, ARMS, EXP, HERE, OUT, ROOT, ROOT_TICKS, SCREEN, load


CONFIG = EXP / "v2748_north_offset_dynamic_paired_transfer"


def original():
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(CONFIG / "dispatch.py", "phase_v2766_north_config")
        return load(CONFIG / "run.py", "phase_v2766_north_runner")
    finally:
        sys.modules["dispatch"] = previous


frozen = original()
STOP, execute = frozen.STOP, frozen.execute
scoped, public_task, tape, stopped = frozen.scoped, frozen.public_task, frozen.tape, frozen.stopped
modules = frozen.modules


def checked_modules(method, phase, base, manifest):
    static, capture, worker, environment = modules()
    saved = base.read(SCREEN / "drive/METHOD_SCREEN.json")
    expected = saved["methods"][method]
    root = ROOT_TICKS[phase]
    assert saved["root_native"] == root
    planner = environment[0].OLD / "rpccr_planner.py"
    assert hashlib.sha256(planner.read_bytes()).hexdigest() == manifest[str(planner.relative_to(ROOT))]
    assert importlib.util.find_spec("rpccr_planner").origin == str(planner)
    replies = base.read(SCREEN / method.lower() / "PROPOSALS.json")
    assert replies["observed_native"] == root and replies["reused_proposal"] == (method == "RP-CCR-AXIS")
    entries = iter(replies["replies"])

    query_factory = static.live_query

    def bind_query(*args):
        live = query_factory(*args)

        def query(plant, packet, route):
            if plant.count != root:
                return live(plant, packet, route)
            assert capture.identity(packet) == saved["observation_sha256"]
            assert route["cursor"] == saved["route_cursor"]
            return next(entries)

        return query

    static.live_query = bind_query
    choose = capture.select

    def select(query, name, vehicle, *args):
        selected, status, reason = choose(query, name, vehicle, *args)
        if vehicle.count == root:
            evidence = None if selected is None else selected[0]
            assert evidence == expected["selected"], (method, "refreshed-root admission mismatch")
            assert status == expected["candidate_classification"] and reason == expected["reason"]
            assert next(entries, None) is None, (method, "different query count at refreshed root")
        return selected, status, reason

    capture.select = select
    brake = worker.committed.zero_proof

    def checked_brake(*args):
        proof, authority = brake(*args)
        if proof["native"] == root:
            assert proof == saved["standalone_brakes"][expected["forecast"]]
        return proof, authority

    worker.committed.zero_proof = checked_brake
    return static, capture, worker, environment


if __name__ == "__main__":
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
    phase, method = ARMS[sys.argv[1]]
    # Mirror the already verified V2765 planner module entry.
    solver_dir = EXP / "v2281_strong_common_comparison"
    sys.path.insert(1, str(solver_dir))
    frozen.OUT, frozen.HERE, frozen.ANCHORS, frozen.ROOT_TICKS, frozen.ARMS = OUT, HERE, ANCHORS, ROOT_TICKS, ARMS
    frozen.modules = lambda: checked_modules(method, phase, base, manifest)
    frozen.main()
