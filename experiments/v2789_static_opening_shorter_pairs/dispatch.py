"""Schedule the same static pairs with the registered shorter bank."""
import importlib
import importlib.util
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
SCOPE = RUNS / HERE.name
WAVE = "phase-v2789-static-opening-shorter-pairs"
PRIOR = RUNS / "v2787_registered_static_opening_pairs"
DIAGNOSIS = RUNS / "v2788_static_dwa_reserve_diagnosis"
DURATIONS = (1600, 800, 400, 160, 80, 5)


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


original = load(EXP / PRIOR.name / "dispatch.py", "phase_v2789_original_static_queue")
ORIGINAL, LAYOUTS, METHODS, QUALIFICATION = original.ORIGINAL, original.LAYOUTS, original.METHODS, original.QUALIFICATION
slot = original.slot
original.SCOPE, original.HERE, original.WAVE = SCOPE, HERE, WAVE


def bind_case(case):
    global KEY, OUT, GRID
    original.bind_case(case)
    KEY, OUT, GRID = case, SCOPE / case, PRIOR / case / "grid"
    static = importlib.import_module("static_policy")
    static.DURATIONS = DURATIONS

    def capture():
        frozen = EXP / "v2671_vertical_equal_long_four_methods"
        selector = static.scoped(frozen, "block_policy.py", "phase_v2789_static_shorter_selection")
        selector.DURATIONS = DURATIONS
        return selector.capture_policy()

    static.capture_policy = capture


def bind_inputs(base, helper, indexer, token):
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(PRIOR)
    closed(DIAGNOSIS)
    inherited, sources, verify = original_bind_inputs(base, helper, indexer, token)
    existing = helper.receipt("phase-v2787-registered-static-opening-pairs-summary")
    diagnosis_receipt = helper.receipt("phase-v2788-static-dwa-reserve-diagnosis-readout")
    ledger = PRIOR / "SUMMARY/drive/RESULT.json"
    evidence = DIAGNOSIS / "drive/RESULT.json"
    import grid

    for receipt, paths in ((existing, [ledger, *grid.verified_grids()]), (diagnosis_receipt, [evidence])):
        for name, digest in verify(base, indexer, token, receipt, paths).items():
            assert inherited.setdefault(name, digest) == digest, name
    binding = base.read(ledger)
    failure = binding["layouts"][LAYOUTS[0]]["DWA"]
    assert binding["static_development_slots"] == 16 and failure["classification"] == "technical_censor"
    screen = base.read(evidence)
    initial = screen["first_failed_span"]
    assert screen["completed"] and initial["minimum_reserve_m"] < 0.
    assert initial["end_native"] - initial["begin_native"] == 2100
    shorter, = [row for row in screen["same_reply_duration_screen"] if row["motion_native"] == DURATIONS[0]]
    assert shorter["eligible"] and shorter["measured_movement_prefix_reserve_m"] > 0.
    assert shorter["predicted_proof"]["admitted"]
    return inherited, [*sources, existing, diagnosis_receipt, ledger, evidence], verify


original_bind_inputs = original.bind_inputs


if __name__ == "__main__":
    sys.modules["dispatch"] = sys.modules["__main__"]
    import grid

    original.grids = grid.verified_grids
    original.bind_inputs = bind_inputs
    try:
        original.main()
    except BaseException:
        (SCOPE / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (SCOPE / "QUEUE_EXIT").write_text("0\n")
