"""Bind the original east physical runner to the observed refreshed root."""
import sys

from dispatch import ANCHORS, ARMS, BINDER_RUN, EXP, HERE, OUT, ROOT_TICKS, load


PRODUCER = EXP / "v2734_east_dynamic_paired_transfer"


def original():
    previous = sys.modules["dispatch"]
    try:
        sys.modules["dispatch"] = load(PRODUCER / "dispatch.py", "east_refreshed_original_config")
        return load(PRODUCER / "run.py", "east_refreshed_original_runner")
    finally:
        sys.modules["dispatch"] = previous


frozen = original()
STOP, modules = frozen.STOP, frozen.modules
execute, tape, stopped = frozen.execute, frozen.tape, frozen.stopped
scoped, public_task = frozen.scoped, frozen.public_task


if __name__ == "__main__":
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    manifest = base.read(OUT / "SOURCE_READBACK.json")["files"]
    phase, method = ARMS[sys.argv[1]]
    sys.path.insert(1, str(EXP / "v2281_strong_common_comparison"))
    entry = load(BINDER_RUN, "east_refreshed_first_root_binding")
    entry.modules = modules
    frozen.OUT, frozen.HERE, frozen.ANCHORS, frozen.ROOT_TICKS, frozen.ARMS = OUT, HERE, ANCHORS, ROOT_TICKS, ARMS
    frozen.modules = lambda: entry.checked_modules(method, phase, base, manifest)
    frozen.main()
