"""Load the verified V2623 block and audit implementations for one phase."""
import sys

from dispatch import ENGINE_SOURCE, OUT, PARENT, ROOTS, load


def configuration(phase):
    phase_dispatch = load(ENGINE_SOURCE / "dispatch.py", "phase_v2627_frozen_engine_inputs")
    phase_dispatch.PRIOR_END = ROOTS[phase]
    phase_dispatch.ROOT_DRIVE = PARENT / f"{phase}-rp-ccr/drive"
    phase_dispatch.SCREEN = OUT / phase / "qualification"
    return phase_dispatch


def engine(phase):
    previous = sys.modules["dispatch"]
    sys.modules["dispatch"] = configuration(phase)
    try:
        return load(ENGINE_SOURCE / "run.py", "phase_v2627_frozen_engine")
    finally:
        sys.modules["dispatch"] = previous


def audit_engine(phase):
    runner = engine(phase)
    context = configuration(phase)
    previous_load = context.load

    def load_source(path, name=None):
        if path == ENGINE_SOURCE / "run.py":
            return runner
        return previous_load(path, name)

    context.load = load_source
    previous = sys.modules["dispatch"]
    sys.modules["dispatch"] = context
    try:
        return load(ENGINE_SOURCE / "audit.py", "phase_v2627_frozen_audit")
    finally:
        sys.modules["dispatch"] = previous
