"""Use the frozen west runner and the original certified-speed selector."""
import sys

from dispatch import ANCHORS, ARMS, EXP, HERE, OUT, ROOT_TICKS, load


WEST = EXP / "v2747_west_dynamic_paired_transfer"
REFERENCE = EXP / "v2766_refreshed_north_five_arm"
SPEED = EXP / "v2757_certified_speed_selection_pilot"


def load_runner(source, name):
    dispatcher = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(source / "dispatch.py", name + "_config")
        return load(source / "run.py", name)
    finally:
        sys.modules["dispatch"] = dispatcher


frozen = load_runner(WEST, "phase_v2780_west_runner")
STOP, execute = frozen.STOP, frozen.execute
scoped = frozen.scoped
public_task, tape, stopped = frozen.public_task, frozen.tape, frozen.stopped
nominal_modules = frozen.modules


def speed_modules(base_modules):
    implementation = load_runner(SPEED, "phase_v2780_original_speed_selector")
    implementation.original_modules = base_modules
    return implementation.modules()


def modules():
    return speed_modules(nominal_modules)


if __name__ == "__main__":
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
    phase, method = ARMS[sys.argv[1]]
    sys.path.insert(1, str(EXP / "v2281_strong_common_comparison"))
    entry = load(REFERENCE / "run.py", "phase_v2780_current_root_binding")
    entry.modules = nominal_modules
    frozen.OUT, frozen.HERE, frozen.ANCHORS, frozen.ROOT_TICKS, frozen.ARMS = OUT, HERE, ANCHORS, ROOT_TICKS, ARMS
    frozen.modules = lambda: speed_modules(lambda: entry.checked_modules(method, phase, base, manifest))
    frozen.main()
