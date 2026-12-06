"""Bind the read-back east schedule and dispatch one protected physical reference."""
from datetime import datetime, timezone
from pathlib import Path
import importlib.util
import os
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
QUALIFICATION = RUNS / "v2674_prospective_braked_reference_screen"
SCREEN = RUNS / "v2679_signed_reference_motion_budget"
PAPER = RUNS / "v2680_prospective_static_paper"
KEY = "east_offset_approach_bar"
WAVE = "phase-v2681-east-signed-reference-physical"
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    while not (PAPER / "QUEUE_EXIT").is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2680-prospective-static-paper"])
        if active.returncode and not (PAPER / "QUEUE_EXIT").is_file():
            raise RuntimeError("The paper readout has no active owner or terminal state")
        time.sleep(2)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(SCREEN)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    receipt = helper.receipt("phase-v2679-signed-reference-motion-budget-readout")
    proof = SCREEN / "SOURCE_READBACK.json"
    result = SCREEN / "drive/RESULT.json"
    schedule = SCREEN / "drive/SIGNED_REQUESTS.json"
    for path in (proof, result, schedule):
        binder.bound_git(base, path, receipt)
    qualified = base.read(result)
    selected = qualified["selected"]
    assert qualified["completed"] and qualified["original_reproduced"] and qualified["layout"] == KEY
    assert qualified["new_physical_steps"] == 0 and selected["modeled_signed_plan_admitted"]
    assert selected["total_native_cap"] == 35000 and len(selected["segments"]) == 5
    assert all(row["passed"] and row["stop_native"] == 2200 for row in selected["segments"])
    assert len(base.read(schedule)) == selected["moving_native"] + 5 * 2200 <= 35000
    previous = EXP / "v2675_prospective_braked_reference_physical/run.py"
    archived = helper.receipt("phase-v2675-prospective-braked-reference-physical-summary")
    previous_capture = helper.receipt("phase-v2675-prospective-braked-reference-physical-north-shifted-west-opening-physical")
    binder.bound_git(base, previous, previous_capture)
    former = RUNS / "v2675_prospective_braked_reference_physical/SUMMARY/drive/RESULT.json"
    binder.bound_git(base, former, archived)
    assert base.read(former)["layouts"][KEY]["classification"] == "unexecuted"
    inherited = base.read(proof)["files"]
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    sources = [proof, result, schedule, receipt, previous, previous_capture, archived, former,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze the separately qualified east signed physical reference", remote, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    label = KEY.replace("_", "-")
    try:
        console = helper.invoke(base, label, "capture", 2400)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    scope = OUT / KEY
    drive = scope / "drive"
    extras = [drive / name for name in ("SIGNED_BLOCKS.jsonl", "CAUSAL_AUDIT.json", "SOURCE_MANIFEST.json")
              if (drive / name).is_file()]
    publication = helper.publish(base, "physical", scope, [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
    result = drive / "RESULT.json"
    if not result.is_file():
        binder.bound_git(base, drive / "FAILURE.json", publication)
        raise RuntimeError("The single physical reference closed with a technical failure")
    for path in (result, *(drive / f"{name}.json" for name in AUDITS)):
        binder.bound_git(base, path, publication)
        assert base.read(path)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
