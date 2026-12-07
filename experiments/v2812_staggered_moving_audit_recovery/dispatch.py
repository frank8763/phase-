"""Bind the sealed positive audit and only the unused negative reference."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
ORIGINAL = RUNS / "v2811_staggered_dynamic_moving_references"
ORIGINAL_WAVE = "phase-v2811-staggered-dynamic-moving-references"
WAVE = "phase-v2812-staggered-moving-audit-recovery"
PRIOR = RUNS / "v2809_staggered_dynamic_zero"
STOPPED = RUNS / "v2810_staggered_stationary_references"
LAYOUT = "north_staggered_opening_negative_offset"
KEYS = POSITIVE, NEGATIVE = tuple(f"{LAYOUT}_{phase}_axis_limit" for phase in ("positive", "negative"))
REQUESTS = RUNS / "v2806_staggered_native_qualification" / LAYOUT / "PREDICTION/drive/SIGNED_REQUESTS.json"
ROUTES = {key: (REQUESTS, 11500, (1., 0.)) for key in KEYS}
TRACE = {key: STOPPED / key / "REFERENCE/drive" for key in KEYS}
CUTOFF = datetime.fromisoformat("2026-12-07T10:51:29+08:00").timestamp()


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(ORIGINAL)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verifier = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py", "audit.py", "reference_capture.py")]
    prior_source = ORIGINAL / "SOURCE_READBACK.json"
    inherited = dict(base.read(prior_source)["files"])

    def bind(tag, paths, raw=()):
        receipt = helper.receipt(tag)
        for key, digest in verifier(base, indexer, token, receipt, paths, release_only=raw).items():
            assert inherited.setdefault(key, digest) == digest, key
        sources.extend((receipt, *(path for path in paths if path not in raw)))

    ledger = ORIGINAL / "SUMMARY/drive/RESULT.json"
    bind(ORIGINAL_WAVE + "-summary", [ledger, prior_source, ORIGINAL / "OWNED_CHILD"])
    original = base.read(ledger)["conditions"]
    assert set(original) == set(KEYS)
    assert original[POSITIVE]["classification"] == "technical_censor" and original[POSITIVE]["failure"]["physical_steps"] == 5885
    assert original[NEGATIVE]["classification"] == "unexecuted" and not (ORIGINAL / NEGATIVE).exists()
    assert len((ORIGINAL / "OWNED_CHILD").read_text().splitlines()) == 1

    old = ORIGINAL / POSITIVE / "drive"
    console = ORIGINAL / f"{POSITIVE.replace('_', '-')}-capture.console"
    bind(ORIGINAL_WAVE + f"-{POSITIVE.replace('_', '-')}-physical",
         [console, *(old / n for n in ("FAILURE.json", "CAPABILITY_SUMMARY.json", "SOURCE_MANIFEST.json",
                                      "REFERENCE_CERTIFICATES.jsonl", "REPLAY.json"))])
    summary = base.read(old / "CAPABILITY_SUMMARY.json")
    assert "minimum_clearance_m" not in summary and "KeyError: 'minimum_clearance_m'" in console.read_text()
    assert summary["actual_native"] == base.read(old / "REPLAY.json")["replay_native"] == 5885
    tape = [old / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "BODY_COMMANDS.json",
            "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz")]
    bind(ORIGINAL_WAVE + f"-{POSITIVE.replace('_', '-')}-physical", tape, tape)

    original_code = EXP / ORIGINAL.name / "run.py"
    patched = (HERE / "reference_capture.py").read_text()
    fix = '                "minimum_clearance_m": stats["minimum_actual_clearance_m"],\n'
    assert patched.count(fix) == 1 and patched.replace(fix, "", 1) == original_code.read_text()
    for key, digest in inherited.items():
        assert record.transport.sha((ROOT / key).read_bytes()) == digest, key

    once, owner, frozen = (OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    freeze(base, record, [*sources, once, ORIGINAL / "QUEUE_EXIT"],
           "Bind the sealed positive audit and the untouched negative moving reference", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    states = {key: {"classification": "unexecuted", "original_classification": original[key]["classification"]} for key in KEYS}
    publications = []
    for key, stage, budget in ((POSITIVE, "recover", 600), (NEGATIVE, "capture", 3600)):
        if time.time() + budget + 240 >= CUTOFF:
            break
        with base.locks():
            assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
            gate.rename(held)
        try:
            console = helper.invoke(base, key.replace("_", "-"), stage, budget)
        finally:
            with base.locks():
                assert not gate.exists()
                held.rename(gate)
        scope = OUT / key
        drive = scope / "drive"
        extra_names = ("REFERENCE_CERTIFICATES.jsonl", "RECONSTRUCTED_CERTIFICATES.jsonl", "SOURCE_MANIFEST.json")
        extras = [drive / name for name in extra_names if (drive / name).is_file()]
        receipt = helper.publish(base, stage, scope, [*sources, once, owner, frozen, console, *extras])
        publications.append(receipt)
        result = drive / "RESULT.json"
        if not result.exists():
            failure = drive / "FAILURE.json"
            verifier(base, indexer, token, receipt, [failure])
            states[key].update(classification="technical_censor", failure=base.read(failure))
            break
        checks = [drive / n for n in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")]
        verifier(base, indexer, token, receipt, [result, *checks])
        assert all(base.read(path)["passed"] for path in checks)
        output = base.read(result)
        assert output["physical_steps"] == base.read(checks[0])["replay_native"] and output["stop_native"] == 2200
        states[key].update(output, release_id=base.read(receipt)["release_id"])
        if output["classification"] == "technical_censor":
            break
    result = OUT / "SUMMARY/drive/RESULT.json"
    result.parent.mkdir(parents=True)
    record.save(result, record.transport.encoded({"conditions": states, "new_method_outcomes": 0, "new_formal_outcomes": 0}))
    receipt = helper.publish(base, "summary", result.parent.parent, [*sources, once, owner, frozen, *publications])
    verifier(base, indexer, token, receipt, [result])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
