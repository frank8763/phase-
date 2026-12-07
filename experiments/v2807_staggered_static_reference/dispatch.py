"""Bind the verified new north reference to one isolated physical capture."""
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
LEGACY = EXP / "v2675_prospective_braked_reference_physical"
AUDIT_SOURCE = EXP / "v2729_new_layout_audit_continuation/audit.py"
QUALIFICATION = RUNS / "v2806_staggered_native_qualification"
WAVE = "phase-v2807-staggered-static-reference"
PARENT = "phase-v2806-staggered-native-qualification"
KEY = "north_staggered_opening_negative_offset"
AUDITS = ("REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 600
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT]).returncode == 0:
        if time.monotonic() >= deadline:
            raise TimeoutError("The V2806 qualification did not close")
        time.sleep(5)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(QUALIFICATION)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.HERE, helper.OUT, helper.WAVE = HERE, OUT, WAVE
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py")]
    inherited = {}

    def bind(tag, files, raw=()):
        receipt = helper.receipt(tag)
        digests = binder(base, indexer, token, receipt, files, release_only=raw)
        for name, digest in digests.items():
            assert inherited.setdefault(name, digest) == digest, name
        sources.extend((receipt, *(path for path in files if path not in raw)))

    summary = QUALIFICATION / "SUMMARY/drive/RESULT.json"
    source = QUALIFICATION / "SOURCE_READBACK.json"
    bind(PARENT + "-summary", [summary, source])
    for name, digest in base.read(source)["files"].items():
        assert inherited.setdefault(name, digest) == digest, name
    qualification = base.read(summary)["layouts"]
    states = {key: {"qualification": row["prediction"], "classification": "unexecuted"} for key, row in qualification.items()}
    assert len(states) == 4 and all(arm["qualification"] == "unexecuted" for key, arm in states.items() if key != KEY)
    label = KEY.replace("_", "-")
    slot = QUALIFICATION / KEY
    ready = states[KEY]["qualification"] == "admitted"
    if ready:
        assert qualification[KEY]["native_zero"] == "admitted"
        predicted = slot / "PREDICTION/drive"
        plan = predicted / "RESULT.json"
        bind(PARENT + "-prediction", [plan, predicted / "SIGNED_REQUESTS.json", slot / "ZERO_INPUTS.json"])
        selected = base.read(plan)["selected"]
        assert selected["modeled_signed_plan_admitted"] and selected["total_native_cap"] == 24000
        assert all(row["passed"] and row["stop_native"] == 2200 for row in selected["segments"])
        native = slot / "REFERENCE/drive"
        raw = [native / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "SENSORS.json.gz", "scene_model.mjb")]
        bind(PARENT + "-native-zero", [native / "RESULT.json", *raw], raw)
        bind("phase-v2728-new-layout-physical-references-summary", [LEGACY / "run.py"])
        bind("phase-v2729-new-layout-audit-continuation-summary", [AUDIT_SOURCE])

    once, inputs, owner = (OUT / key for key in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    freeze(base, record, [once, *sources], "Bind the qualified staggered north physical reference and original independent audit", inputs, inherited)
    publications = []
    if ready:
        gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, label, "capture", 2400)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / KEY
        drive = scope / "drive"
        result = drive / "RESULT.json"
        extras = [drive / name for name in ("SIGNED_BLOCKS.jsonl", "CAUSAL_AUDIT.json", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl",
                                             "SOURCE_MANIFEST.json") if (drive / name).is_file()]
        receipt = helper.publish(base, "physical", scope, [once, *sources, inputs, owner, console, *extras])
        publications.append(receipt)
        if result.is_file():
            audits = [drive / (name + ".json") for name in AUDITS]
            binder(base, indexer, token, receipt, [result, *audits])
            assert all(base.read(path)["passed"] for path in audits)
            row = base.read(result)
            assert row["stop_native"] == 2200 and row["physical_steps"] == base.read(audits[0])["replay_native"]
            states[KEY].update(row, release_id=base.read(receipt)["release_id"])
        else:
            failure = drive / "FAILURE.json"
            binder(base, indexer, token, receipt, [failure])
            states[KEY].update(classification="technical_censor", failure=base.read(failure))

    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"layouts": states, "new_formal_assignments": 0}))
    receipt = helper.publish(base, "summary", result.parent.parent, [once, *sources, inputs, owner, *publications])
    binder(base, indexer, token, receipt, [result])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
