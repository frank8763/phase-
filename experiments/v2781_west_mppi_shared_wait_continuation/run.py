"""Reuse the original west continuation with its exact measured post-wait prefix."""
import sys

from dispatch import ANCHORS, ARMS, EXP, HERE, OUT, ROOT_TICKS, load


WEST = EXP / "v2747_west_dynamic_paired_transfer"
REFERENCE = EXP / "v2766_refreshed_north_five_arm"


def original():
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(WEST / "dispatch.py", "phase_v2781_original_west_config")
        return load(WEST / "run.py", "phase_v2781_original_west_runner")
    finally:
        sys.modules["dispatch"] = previous


frozen = original()
STOP, execute, scoped = frozen.STOP, frozen.execute, frozen.scoped
public_task, stopped, modules = frozen.public_task, frozen.stopped, frozen.modules
read_tape = frozen.tape


def tape(scope):
    trace, initial, packets, commands, contacts = read_tape(scope)
    for phase, anchor in ANCHORS.items():
        if scope == anchor:
            n = ROOT_TICKS[phase]
            assert len(commands) >= n and packets[n//5]["native_tick"] == n
            return ({key: value[:n] for key, value in trace.items()}, initial,
                    packets[:n//5 + 1], commands[:n], contacts[:n + 1])
    return trace, initial, packets, commands, contacts


if __name__ == "__main__":
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
    phase, method = ARMS[sys.argv[1]]
    sys.path.insert(1, str(EXP / "v2281_strong_common_comparison"))
    entry = load(REFERENCE / "run.py", "phase_v2781_first_root_binding")
    entry.modules = modules
    frozen.OUT, frozen.HERE, frozen.ANCHORS, frozen.ROOT_TICKS, frozen.ARMS = OUT, HERE, ANCHORS, ROOT_TICKS, ARMS
    frozen.reference.tape = tape
    frozen.modules = lambda: entry.checked_modules(method, phase, base, manifest)
    frozen.main()
