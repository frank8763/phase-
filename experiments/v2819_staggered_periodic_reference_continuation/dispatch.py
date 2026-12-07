"""Bind, execute and independently archive one matched continuation."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
SOURCE = RUNS / "v2813_staggered_common_delay_references"
V2817 = RUNS / "v2817_staggered_same_input_brake/drive/RESULT.json"
WAVE = "phase-v2819-staggered-periodic-reference-continuation"
KEY = "north_staggered_opening_negative_offset_positive_axis_limit"
KEYS = (KEY,)
TICK, EXTRA, STOP = 8320, 1600, 2200
REQUESTS = OUT / "SCOPED_REQUESTS.json"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


parent = load(EXP / "v2813_staggered_common_delay_references/dispatch.py", "phase_frozen_reference_inputs")
DEPARTURE, PRIOR, TRACE = parent.DEPARTURE, parent.PRIOR, {KEY: parent.TRACE[KEY]}
CAP = TICK - DEPARTURE + EXTRA
ROUTES = {KEY: (REQUESTS, CAP, parent.ROUTES[KEY][2])}


def main():
    assert os.sched_getaffinity(0) == {5}
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    old = SOURCE / KEY / "drive"
    label = KEY.replace("_", "-")
    baseline_receipt = helper.receipt(f"phase-v2813-staggered-common-delay-references-{label}-physical")
    baseline = [old / name for name in ("RESULT.json", "TRAJECTORY_AUDIT.json", "REFERENCE_CERTIFICATES.jsonl")]
    diagnostic_receipt = helper.receipt("phase-v2817-staggered-same-input-brake-readout")
    saved_sources = V2817.parents[1] / "SOURCE_READBACK.json"
    inherited = verify(base, indexer, token, diagnostic_receipt, [V2817, saved_sources])
    inherited.update(base.read(saved_sources)["files"])
    inherited.update(verify(base, indexer, token, baseline_receipt, baseline))
    for name, sha in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == sha, name
    archived = base.read(baseline[0])
    assert archived["classification"] == "safety_refusal" and archived["physical_steps"] == TICK + STOP
    positive = base.read(V2817)["roots"]["positive"]
    expected = positive["periodic_intersection"]
    assert positive["native_tick"] == TICK and positive["periodic_coverage_passed"]
    assert expected["admitted"] and expected["motion_native"] == 5 and expected["stop_native"] == STOP
    requests = base.read(parent.REQUESTS)
    assert len(requests) == parent.ROUTES[KEY][1] + STOP
    assert requests[TICK - DEPARTURE] == expected["request"]
    assert all(command == [0., 0.] for command in requests[-STOP:])

    once, owner, source = (OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(REQUESTS, record.transport.encoded(requests[:CAP] + requests[-STOP:]))
    files = [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "dispatch.py")]
    files.extend((once, REQUESTS, *baseline, baseline_receipt, V2817, saved_sources, diagnostic_receipt))
    freeze(base, record, files, "Freeze a bounded periodic continuation of the positive staggered reference",
           source, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert "V2819" in gate.read_text() and not held.exists()
        gate.rename(held)
    try:
        console = helper.invoke(base, label, "capture", 3600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    drive = OUT / KEY / "drive"
    extras = [drive / name for name in ("REFERENCE_CERTIFICATES.jsonl", "RECONSTRUCTED_CERTIFICATES.jsonl", "SOURCE_MANIFEST.json")
              if (drive / name).is_file()]
    receipt = helper.publish(base, "positive-physical", OUT / KEY, [*files, source, owner, console, *extras])
    result = drive / "RESULT.json"
    if not result.is_file():
        verify(base, indexer, token, receipt, [drive / "FAILURE.json"])
        raise RuntimeError("The registered continuation has a technical censor")
    audits = [drive / name for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")]
    verify(base, indexer, token, receipt, [result, *audits])
    assert all(base.read(path)["passed"] for path in audits)
    outcome = base.read(result)
    assert outcome["stop_native"] == STOP
    new_motion = max(0, outcome["physical_steps"] - TICK - STOP)
    assert new_motion <= EXTRA
    summary = OUT / "SUMMARY/drive/RESULT.json"
    summary.parent.mkdir(parents=True)
    record.save(summary, record.transport.encoded({
        "positive": outcome, "archived_positive_baseline": archived,
        "physical_release_id": base.read(receipt)["release_id"],
        "new_motion_after_matched_root": new_motion,
        "new_reference_assignments": 1, "new_formal_assignments": 0, "new_method_assignments": 0,
    }))
    published = helper.publish(base, "summary", summary.parent.parent, [source, owner, receipt, *files])
    verify(base, indexer, token, published, [summary])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
