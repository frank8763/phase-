"""Use the south plant and the already verified first-root comparison binding."""
import sys

from dispatch import ANCHORS, ARMS, EXP, HERE, OUT, ROOT_TICKS, load


PRODUCER = EXP / "v2746_south_dynamic_paired_transfer"
FIVE_ARM = EXP / "v2766_refreshed_north_five_arm"


def south_runner():
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(PRODUCER / "dispatch.py", "phase_v2779_original_south_config")
        return load(PRODUCER / "run.py", "phase_v2774_original_south_runner")
    finally:
        sys.modules["dispatch"] = previous


frozen = south_runner()
STOP, execute = frozen.STOP, frozen.execute
scoped, public_task, tape, stopped = frozen.scoped, frozen.public_task, frozen.tape, frozen.stopped
modules = frozen.modules


if __name__ == "__main__":
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
    phase, method = ARMS[sys.argv[1]]
    sys.path.insert(1, str(EXP / "v2281_strong_common_comparison"))
    entry = load(FIVE_ARM / "run.py", "phase_v2779_first_root_binding")
    entry.modules = modules
    frozen.OUT, frozen.HERE, frozen.ANCHORS, frozen.ROOT_TICKS, frozen.ARMS = OUT, HERE, ANCHORS, ROOT_TICKS, ARMS
    frozen.modules = lambda: entry.checked_modules(method, phase, base, manifest)
    frozen.main()
