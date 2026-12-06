"""Scope the frozen native screen to the verified second full stops."""
import importlib.util
import json
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2607-vertical-second-stop-goal-screen"
ORIGINAL = EXP / "v2604_vertical_stopped_native_continuation"
PARENT = RUNS / "v2606_vertical_continuation_readback_recovery"
PARENT_TAG = "phase-v2606-vertical-continuation-readback-recovery"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def configured():
    summary = json.loads((PARENT / "SUMMARY/drive/RESULT.json").read_bytes())
    scope = load(ORIGINAL / "dispatch.py")
    scope.OUT, scope.HERE, scope.WAVE = OUT, HERE, WAVE
    scope.SHORT = scope.LONG = PARENT
    scope.LABELS = {method: (PARENT, PARENT_TAG, arm) for arm, method in (("west-rpp", "RPP"), ("west-dwa", "DWA"))
                    if summary["arms"][arm].get("passed") and summary["arms"][arm]["classification"] == "other_nonarrival"}
    assert scope.LABELS
    return scope


def bind_worker():
    sys.modules["dispatch"] = configured()


def main():
    scope = configured()
    original_load = scope.load

    def bind_sources(path, name=None):
        module = original_load(path, name)
        if path == EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py":
            freeze = module.git_scope

            def freeze_with_original(base, record, sources, message, output, inherited=()):
                originals = [ORIGINAL / "dispatch.py", ORIGINAL / "run.py"]
                summary = PARENT / "SUMMARY/drive/RESULT.json"
                receipt = RUNS / f"{PARENT_TAG}-summary-20261206-transport/REMOTE_CLOSURE.json"
                binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
                binder.bound_git(base, summary, receipt)
                freeze(base, record, [*sources, *originals, summary, receipt], message, output, inherited)

            module.git_scope = freeze_with_original
        return module

    scope.load = bind_sources
    scope.main()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
