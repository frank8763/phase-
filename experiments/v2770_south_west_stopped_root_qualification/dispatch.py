"""Bind two sealed refused roots and run the original saved-state interface."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2770-south-west-stopped-root-qualification"
SCOPES = {
    "south_positive": (RUNS / "v2759_south_certified_speed_transfer", "phase-v2759-south-certified-speed-transfer",
                       "positive-rp-ccr", "v2746_south_dynamic_paired_transfer"),
    "west_negative": (RUNS / "v2760_west_certified_speed_transfer", "phase-v2760-west-certified-speed-transfer",
                      "negative-rp-ccr", "v2747_west_dynamic_paired_transfer"),
}
TERMINAL = ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")
TAPE = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
                           "phase-v2769-refreshed-root-claim-review"]).returncode != 0
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    inherited = {}
    assignments = {}

    for layout, (scope, unit, arm, pair) in SCOPES.items():
        closed(scope)
        source = scope / "SOURCE_READBACK.json"
        drive = scope / arm / "drive"
        anchor = helper.receipt(f"{unit}-{arm}")
        index = indexer.indexed_members(base, anchor, token)
        evidence = [source, *(drive / name for name in TERMINAL)]
        for path in evidence:
            proof = binder.bound_git(base, path, anchor)
            name = str(path.relative_to(ROOT))
            assert index[name] == proof["git_readback"]["files"][name], name
        result = base.read(drive / "RESULT.json")
        assert result["classification"] == "safety_refusal" and result["stop_native"] == 2200 and result["replay_error"] == 0
        assert result["physical_steps"] in (6025, 6100)
        assert all(base.read(drive / name)["passed"] for name in TERMINAL)
        assert result["minimum_clearance_m"] >= .15 and result["bad_contacts"] == 0
        for name, digest in base.read(source)["files"].items():
            if name.startswith(("experiments/", "runtime/")) or Path(name).suffix == ".so" or name.endswith("/TASK.json"):
                assert inherited.setdefault(name, digest) == digest, name
        for file in [*(drive / "vehicle" / name for name in TAPE), *evidence]:
            name = str(file.relative_to(ROOT))
            assert inherited.setdefault(name, index[name]) == index[name]
        assignments[layout] = {"phase": result["phase"], "root_native": result["physical_steps"],
                               "pair_source": pair, "anchor_release_id": proof["release_id"]}
        sources.extend([anchor, *evidence])
    native_screen = EXP / "v2758_pilot_positive_stopped_root_screen"
    receipt = helper.receipt("phase-v2758-pilot-positive-stopped-root-screen-readout")
    index = indexer.indexed_members(base, receipt, token)
    for path in (native_screen / "dispatch.py", native_screen / "run.py"):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, index[name]) == index[name] == proof["git_readback"]["files"][name]
    sources.append(receipt)
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner, plan = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD", "ASSIGNMENTS.json"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    record.save(plan, record.transport.encoded(assignments))
    owner.touch(exist_ok=False)
    sources.extend((once, plan))
    freeze(base, record, sources, "Bind the two closed refusal roots to the original native screen", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 1800)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    sidecars = sorted(OUT.glob("*/*/PROPOSALS.json")) + sorted(OUT.glob("*/*/CANDIDATES.jsonl"))
    states = {}
    for layout in SCOPES:
        path = OUT / layout / "RESULT.json"
        if path.is_file():
            sidecars.append(path)
            states[layout] = "screened"
        else:
            states[layout] = "technical_censor" if path.parent.is_dir() else "unexecuted"
    statuses = OUT / "SCREEN_DISPOSITIONS.json"
    record.save(statuses, record.transport.encoded(states))
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, statuses, *sidecars])
    terminal = result if result.is_file() else result.with_name("FAILURE.json")
    index = indexer.indexed_members(base, receipt, token)
    for path in (terminal, statuses, *sidecars):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == index[name]
    data = base.read(result)
    assert set(data["roots"]) == set(SCOPES)
    assert data["new_vehicle_steps"] == data["new_physical_replay_steps"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
