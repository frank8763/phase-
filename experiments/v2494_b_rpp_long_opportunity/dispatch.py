"""Run the single prospective ablation after its matched-command preflight."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2494-b-rpp-long-opportunity"
CASE = "visible_crossing_B"
SITE = "plus30"
ARMS = ("rpp",)
REFERENCE = RUNS / "v2406_joint_crossing_references"
PARENT = RUNS / "v2407_joint_crossing_pairs"
ROOTS = {}
DENSE = PARENT / f"{SITE}/{CASE}/DENSE/drive"
WITNESS = RUNS / "v2491_b_controlled_commitment_certificates"
WITNESS_WAVE = "phase-v2491-b-controlled-commitment-certificates"
NATIVE = RUNS / "v2485_b_opposite_native_feedback"
NATIVE_WAVE = "phase-v2485-b-opposite-native-feedback"
REPORT = RUNS / "v2493_b_controlled_commitment_paper"
REPORT_WAVE = "phase-v2493-b-controlled-commitment-paper"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    terminal = REPORT / "QUEUE_EXIT"
    deadline = time.monotonic() + 4860
    while not terminal.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", REPORT_WAVE]).returncode == 0
        time.sleep(8)
    verify_closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    assert terminal.read_text().strip() == "0"
    verify_closed(WITNESS)
    template = load(EXP / "v2485_b_opposite_native_feedback/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = helper.load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "One RPP native proposal with the same long-duration opportunity at the verified B root."
        return api(route, value=value)

    base.transport_api = record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]

    def bind(path, tag):
        receipt = helper.receipt(tag)
        binder.bound_git(base, path, receipt)
        source.extend((path, receipt))
        return base.read(path)

    witness_tag = WITNESS_WAVE + "-readout"
    witness = bind(WITNESS / "drive/RESULT.json", witness_tag)
    assert witness["passed"] and witness["new_physical_steps"] == 0
    prior = bind(NATIVE / "SUMMARY/drive/RESULT.json", NATIVE_WAVE + "-summary")
    assert prior["archived_long_comparator"]["development_pose_arrival"]
    assert bind(REPORT / "drive/RESULT.json", REPORT_WAVE + "-readout")["passed"]
    durations = witness["eligible_native_long_durations"]["rpp"]
    classification = {"classification": "unexecuted", "actual_native": 0,
                      "reason": "no_joint_goal_and_safety_certificate_in_the_frozen_bank"}
    receipts = []
    if witness["common_hold"]["common_safety_prediction_pass"] and durations:
        assert durations == [2100]
        native_tag = NATIVE_WAVE + "-rpp-physical"
        original = NATIVE / SITE
        inherited = bind(original / "SOURCE_READBACK.json", native_tag)["files"]
        source.append(EXP / "v2485_b_opposite_native_feedback/dispatch.py")
        package = OUT / SITE
        package.mkdir()
        for name in ("CANDIDATE_TASKS.json", "PREFLIGHT.json", "ACTUAL_REFERENCE_INPUTS.json", "EXPECTED_CAUSAL_ROOT.json"):
            bind(original / name, native_tag)
            path = package / name
            record.save(path, (original / name).read_bytes())
            source.append(path)
        assert all(binder.digest(record, ROOT / name) == sha for name, sha in inherited.items())
        frozen = package / "SOURCE_READBACK.json"
        transfer.git_scope(base, record, source, "Freeze the prospective RPP B long-duration arm", frozen, inherited)
        admission = package / "ADMISSION_READBACK.json"
        record.save(admission, frozen.read_bytes())
        ready, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
        with base.locks():
            assert ready.read_text().startswith("V2332 alternate dynamic phase closed")
            ready.rename(saved)
        arm = "rpp"
        try:
            classification, receipt = template.run_arm(base, helper, binder, arm, package / CASE / arm,
                                                       [*source, frozen, admission])
            receipts.extend((receipt, frozen, admission))
        finally:
            with base.locks():
                assert not ready.exists()
                saved.rename(ready)
    output = OUT / "SUMMARY"
    (output / "drive").mkdir(parents=True)
    record.save(output / "drive/RESULT.json", record.transport.encoded({
        "rpp_long_opportunity": classification, "dense_anchor": prior["archived_long_comparator"],
        "qualification": witness, "new_formal_tasks": 0,
    }))
    owner = OUT / "OWNED_CHILD"
    helper.publish(base, "summary", output, [*source, *receipts, *([owner] if owner.is_file() else [])])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
