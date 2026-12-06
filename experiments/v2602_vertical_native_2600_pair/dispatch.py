"""Run the same frozen physical implementation with a new matched duration."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import sys


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2602-vertical-native-2600-pair"
BLOCK = 2600
ARMS = ("west-rpp", "west-dwa")
DIAGNOSIS = RUNS / "v2601_vertical_native_reserve_diagnosis"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


physical = load(EXP / "v2599_vertical_native_matched_commitment/dispatch.py")


def bind_worker(here):
    """Resolve the frozen worker's dispatch imports against this run's parameters."""
    scoped = load(physical.HERE / "dispatch.py", "phase_2602_frozen_scope")
    scoped.HERE, scoped.OUT, scoped.WAVE = here, OUT, WAVE
    scoped.BLOCK, scoped.READY = BLOCK, ARMS
    scoped.ARMS = {arm: physical.ARMS[arm] for arm in ARMS}
    sys.modules["dispatch"] = scoped
    return scoped


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (physical.OUT, DIAGNOSIS, physical.qualified.OUT):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    proof = DIAGNOSIS / "SOURCE_READBACK.json"
    diagnosis = DIAGNOSIS / "drive/RESULT.json"
    diagnosis_receipt = helper.receipt("phase-v2601-vertical-native-reserve-diagnosis-readout")
    binder.bound_git(base, proof, diagnosis_receipt)
    binder.bound_git(base, diagnosis, diagnosis_receipt)
    evidence = base.read(diagnosis)
    assert evidence["passed"] and evidence["original_west_rpp_classification"] == "technical_censor"
    inherited = base.read(proof)["files"]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name

    prior = physical.qualified.OUT / "drive/RESULT.json"
    prior_receipt = helper.receipt(f"{physical.qualified.WAVE}-readout")
    binder.bound_git(base, prior, prior_receipt)
    west = base.read(prior)["phases"]["west"]["proposals"]
    assignments = {}
    for label in ARMS:
        phase, method = physical.ARMS[label]
        expected = west[method]["horizons"][str(BLOCK)]
        assert expected["proof"]["admitted"] and expected["followup_eligible"]
        assignments[label] = {"phase": phase, "method": method, "motion_native": BLOCK,
                              "modeled_progress_m": expected["modeled_distance_reduction_m"],
                              "classification": "unexecuted"}
    ledger, once, remote = (OUT / name for name in ("ASSIGNMENTS.json", "QUEUE.once", "SOURCE_READBACK.json"))
    record.save(ledger, record.transport.encoded(assignments))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    sources.extend(physical.HERE / name for name in ("dispatch.py", "run.py", "audit.py"))
    sources.extend((diagnosis_receipt, diagnosis, proof, prior_receipt, prior, ledger, once))
    freeze(base, record, sources, "Freeze the matched shorter west native commitments", remote, inherited)
    review, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    owner = OUT / "OWNED_CHILD"

    def invoke(label, stage, seconds):
        with base.locks():
            assert review.read_text().startswith("V2332 alternate dynamic phase closed")
            review.rename(held)
        try:
            return helper.invoke(base, label, stage, seconds)
        finally:
            with base.locks():
                assert not review.exists()
                held.rename(review)

    console = invoke("saved", "preflight", 300)
    screen_scope = OUT / "PRECHECK"
    preflight_receipt = helper.publish(base, "preflight", screen_scope, [*sources, remote, console, owner])
    preflight = screen_scope / "drive/RESULT.json"
    if preflight.is_file():
        binder.bound_git(base, preflight, preflight_receipt)
    closures = [preflight_receipt]
    if preflight.is_file() and base.read(preflight)["admitted"]:
        for label in ARMS:
            console = invoke(label, "capture", 1400)
            scope = OUT / label
            drive = scope / "drive"
            extras = [drive / name for name in ("APPROACH_CERTIFICATES.jsonl", "REFUGE_CERTIFICATES.jsonl",
                      "DECISION.json", "PREFLIGHT.json", "SOURCE_MANIFEST.json", "CAUSAL_AUDIT.json")
                      if (drive / name).is_file()]
            receipt = helper.publish(base, label + "-physical", scope,
                                     [*sources, remote, console, owner, preflight, preflight_receipt, *extras])
            closures.append(receipt)
            result = drive / "RESULT.json"
            if result.is_file():
                for path in (result, *(drive / (name + ".json") for name in physical.AUDITS)):
                    binder.bound_git(base, path, receipt)
                    assert base.read(path)["passed"]
                assignments[label].update(base.read(result))
            else:
                failure = drive / "FAILURE.json"
                binder.bound_git(base, failure, receipt)
                assignments[label].update(classification="technical_censor", failure=base.read(failure))
            assignments[label]["release_id"] = base.read(receipt)["release_id"]
            if assignments[label]["classification"] == "technical_censor":
                break
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({
        "preflight_release": base.read(preflight_receipt)["release_id"],
        "preflight_admitted": preflight.is_file() and base.read(preflight)["admitted"],
        "arms": assignments, "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", summary.parent.parent, [once, ledger, remote, *closures])
    binder.bound_git(base, summary, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
