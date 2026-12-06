"""Bind verified static reference schedules and execute the eligible layouts."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
QUALIFICATION = RUNS / "v2674_prospective_braked_reference_screen"
PRECEDING = "phase-v2674-prospective-braked-reference-screen"
WAVE = "phase-v2675-prospective-braked-reference-physical"
LAYOUTS = ("north_shifted_west_opening", "east_offset_approach_bar")
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic() + 32400
    os.chdir(ROOT)
    while not (QUALIFICATION / "QUEUE_EXIT").is_file():
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", PRECEDING]).returncode:
            raise RuntimeError("The full braking qualifier has no active owner or terminal state")
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(QUALIFICATION)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    summary = QUALIFICATION / "SUMMARY/drive/RESULT.json"
    readback = QUALIFICATION / "SOURCE_READBACK.json"
    qualifier = helper.receipt(PRECEDING + "-summary")
    for path in (summary, readback):
        binder.bound_git(base, path, qualifier)
    planned = base.read(summary)["layouts"]
    inherited = base.read(readback)["files"]
    sources = [summary, readback, qualifier, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py"))]
    states = {}
    for key in LAYOUTS:
        states[key] = {"classification": "unexecuted", "qualification": planned[key]["prediction"]}
        if planned[key]["prediction"] != "admitted":
            continue
        label = key.replace("_", "-")
        plans = QUALIFICATION / key / "PREDICTION/drive"
        received = helper.receipt(PRECEDING + f"-{label}-prediction")
        zero = helper.receipt(PRECEDING + f"-{label}-native-zero")
        approved = plans / "RESULT.json"
        for path in (approved, plans / "SIGNED_REQUESTS.json", QUALIFICATION / key / "ZERO_INPUTS.json"):
            binder.bound_git(base, path, received)
            sources.append(path)
        selected = base.read(approved)["selected"]
        assert selected["modeled_signed_plan_admitted"] and selected["total_native_cap"] == 24000
        assert all(row["passed"] and row["stop_native"] == 2200 for row in selected["segments"])
        indexed = indexer.indexed_members(base, zero, token)
        for path, sha in base.read(QUALIFICATION / key / "ZERO_INPUTS.json")["files"].items():
            assert indexed[path] == sha
            assert inherited.setdefault(path, sha) == sha, path
        sources.extend((received, zero))
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once, remote = OUT / "QUEUE.once", OUT / "SOURCE_READBACK.json"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources.append(once)
    freeze(base, record, sources, "Freeze prospective static physical references and complete braking evidence", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    publications = []
    for key in LAYOUTS:
        if states[key]["qualification"] != "admitted":
            continue
        if time.monotonic() + 2700 > deadline:
            break
        label, scope = key.replace("_", "-"), OUT / key
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        drive = scope / "drive"
        extras = [drive / name for name in ("SIGNED_BLOCKS.jsonl", "CAUSAL_AUDIT.json", "SOURCE_MANIFEST.json")
                  if (drive / name).is_file()]
        receipt = helper.publish(base, f"{label}-physical", scope,
                                 [*sources, remote, console, OUT / "OWNED_CHILD", *extras])
        publications.append(receipt)
        result = drive / "RESULT.json"
        if not result.is_file():
            failure = drive / "FAILURE.json"
            binder.bound_git(base, failure, receipt)
            states[key].update(classification="technical_censor", failure=base.read(failure))
            break
        for path in (result, *(drive / f"{name}.json" for name in AUDITS)):
            binder.bound_git(base, path, receipt)
            assert base.read(path)["passed"]
        states[key].update(base.read(result), release_id=base.read(receipt)["release_id"])
    total = OUT / "SUMMARY/drive/RESULT.json"
    total.parent.mkdir(parents=True)
    record.save(total, record.transport.encoded({"layouts": states, "new_formal_method_assignments": 0}))
    receipt = helper.publish(base, "summary", total.parent.parent, [once, remote, *publications])
    binder.bound_git(base, total, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
