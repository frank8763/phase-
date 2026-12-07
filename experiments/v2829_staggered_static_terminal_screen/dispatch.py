"""Bind the four V2814 outcomes and dispatch the original terminal screen."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2814_staggered_static_four_methods"
QUALIFICATION = RUNS / "v2806_staggered_native_qualification"
SCREEN = EXP / "v2792_static_shared_terminal_screen"
BANK_DIR = EXP / "v2657_staggered_rpccr_terminal_screen"
WAVE = "phase-v2829-staggered-static-terminal-screen"
PARENT_WAVE = "phase-v2814-staggered-static-four-methods"
CASE = "north_staggered_opening_negative_offset"
METHODS = ("RP-CCR", "RPP", "DWA", "MPPI")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


BANK = load(BANK_DIR / "dispatch.py", "phase_v2829_original_bank")


def small_asset_readback(record):
    original = record.get_bytes

    def download(asset, token, expected=None):
        if asset["size"] > 4 * 1024**2:
            return original(asset, token, expected)
        endpoint = f"{record.API}/releases/assets/{asset['id']}"
        for attempt in range(3):
            try:
                returned = record.transport.run(
                    [str(record.transport.GH), "api", endpoint, "-H", "Accept: application/octet-stream"],
                    timeout=25).stdout
            except (RuntimeError, subprocess.TimeoutExpired):
                if attempt == 2:
                    raise
                continue
            digest = asset.get("digest")
            if (len(returned) == asset["size"] and (expected is None or returned == expected)
                    and (not digest or digest == "sha256:" + record.transport.sha(returned))):
                return returned
        raise OSError(f"Cannot verify downloaded bytes for {asset['name']}")

    record.get_bytes = download


def main():
    assert os.sched_getaffinity(0) == {5}
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    small_asset_readback(record)
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    ledger, manifest = PARENT / "SUMMARY/drive/RESULT.json", PARENT / "SOURCE_READBACK.json"
    task = QUALIFICATION / CASE / "TASK.json"
    inherited = dict(base.read(manifest)["files"])
    sources = [ledger, manifest, task, SCREEN / "run.py", SCREEN / "PROTOCOL.md"]
    previous = OUT / "PRECLAIM_FAILURE_01"
    if previous.exists():
        failure = base.read(previous / "RESULT.json")
        assert not failure["claimed"] and failure["new_vehicle_steps"] == 0
        assert (datetime.fromisoformat(failure["cutoff"]) - datetime.now(timezone.utc)).total_seconds() > 1000
        sources += sorted(previous.iterdir())

    def bind(tag, paths, tapes=()):
        receipt = helper.receipt(tag)
        for name, digest in verify(base, indexer, token, receipt, [*paths, *tapes], release_only=tapes).items():
            assert inherited.setdefault(name, digest) == digest, name
        sources.append(receipt)

    bind(PARENT_WAVE + "-summary", [ledger, manifest])
    bind("phase-v2792-static-shared-terminal-screen-readout", [SCREEN / "run.py", SCREEN / "PROTOCOL.md"])
    bank_files = [BANK_DIR / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    bind("phase-v2657-staggered-rpccr-terminal-screen-readout", bank_files)
    assert BANK.SPEEDS == (.04, -.04, .06) and BANK.DURATIONS == (160, 320, 480, 640)
    summary = base.read(ledger)
    assert summary["static_development_slots"] == 4 and summary["new_formal_assignments"] == 0
    rows = summary["layouts"][CASE]
    assert set(rows) == set(METHODS)
    assignments = {}
    for method in METHODS:
        row = rows[method]
        label = method.lower()
        entry = {"layout": CASE, "method": method, "prior": row}
        assignments[label] = entry
        disposition = row["classification"]
        if disposition in ("strict_arrival", "technical_censor", "unexecuted"):
            entry["screen_eligibility"] = disposition
            continue
        assert disposition in ("safety_refusal", "other_nonarrival")
        if row["terminal_distance_m"] > .50:
            entry["screen_eligibility"] = "outside_analysis_band"
            continue
        entry["screen_eligibility"] = "eligible"
        drive = PARENT / CASE / label / "drive"
        evidence = [drive / (name + ".json") for name in (
            "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
        tapes = [drive / "vehicle" / name for name in (
            "SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
            "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz")]
        bind(f"{PARENT_WAVE}-north-{label}", evidence, tapes)
        assert all(base.read(path)["passed"] for path in evidence)
        assert all(row[key] == value for key, value in base.read(evidence[0]).items())
        assert row["bad_contacts"] == row["replay_error"] == 0 and row["stop_native"] == 2200
        assert base.read(evidence[1])["replay_native"] == row["physical_steps"]
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    once, plan, owner, frozen = (OUT / name for name in (
        "QUEUE.once", "ASSIGNMENTS.json", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    record.save(plan, record.transport.encoded(assignments))
    sources += [once, plan, *bank_files, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Freeze the staggered north static terminal screen", frozen, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        assert "V2829" in gate.read_text() and not held.exists()
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, console, owner])
    verify(base, indexer, token, receipt, [result if result.is_file() else result.with_name("FAILURE.json")])
    outcome = base.read(result)
    assert outcome["completed"] and set(outcome["entries"]) == set(assignments)
    assert outcome["new_vehicle_steps"] == outcome["new_native_queries"] == outcome["new_physical_replay_steps"] == 0
    for entry in outcome["entries"].values():
        if entry.get("screen", {}).get("screen_disposition") == "completed":
            assert len(entry["screen"]["attempts"]) == 12


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
