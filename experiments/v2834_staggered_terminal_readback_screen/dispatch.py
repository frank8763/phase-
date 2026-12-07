"""Run one saved-root screen after verified recovery of its remote inputs."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
ORIGINAL = RUNS / "v2829_staggered_static_terminal_screen"
SEALED = RUNS / "v2833_staggered_terminal_unused_screen"
TRANSPORT = EXP / SEALED.name / "git_transport.py"
PARENT = RUNS / "v2814_staggered_static_four_methods"
QUALIFICATION = RUNS / "v2806_staggered_native_qualification"
WAVE = "phase-v2834-staggered-terminal-readback-screen"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prior = load(EXP / ORIGINAL.name / "dispatch.py", "phase_v2834_original_scope")
BANK = prior.BANK


def main():
    assert os.sched_getaffinity(0) == {5}
    elapsed_from = time.monotonic()
    with (OUT / "DISPATCH.json").open("x") as stamp:
        json.dump({"started_at": datetime.now(timezone.utc).isoformat(),
                   "maximum_seconds": 1800, "registered_screens": 1}, stamp)
    sealed = SEALED / "TERMINAL.json"
    restored = SEALED / "POST_WINDOW_READBACK.json"
    history = json.loads(sealed.read_text())
    assert history["status"] == "expired_unexecuted" and history["unexecuted_screens"] == 1
    assert history["cutoff"] < history["checked_at"] and not history["cpu2_started"]
    assert not any((SEALED / name).exists() for name in (
        "QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json", "drive", "PRIOR_REVIEW_GATE"))
    assert (SEALED / "QUEUE_EXIT").read_text().strip() == "1"
    state = json.loads(restored.read_text())["checks"]
    assert state["git_object_api"]["ok"] and state["paper_release"]["ok"]
    assert all(row["ok"] for row in state["screen_release_indexes"]["result"].values())
    inactive = subprocess.check_output(["systemctl", "--user", "list-units", "--no-legend",
        "phase-v2829*.service", "phase-v2833*.service"], text=True, timeout=8)
    assert not inactive.strip()
    original_failure = ORIGINAL / "PRECLAIM_FAILURE_01/RESULT.json"
    cutoff = datetime.fromisoformat(prior.load(EXP / "v2323_global_static_pair/dispatch.py").read(original_failure)["cutoff"])
    assert datetime.now(timezone.utc) > cutoff
    assert (ORIGINAL / "QUEUE_EXIT").read_text().strip() == "1"
    assert (ORIGINAL / "QUEUE.once").is_file() and (ORIGINAL / "OWNED_CHILD").read_bytes() == b""
    assert not (ORIGINAL / "drive").exists() and not (ORIGINAL / "SOURCE_READBACK.json").exists()

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    transport = load(TRANSPORT)
    transport.use_object_api(base)
    transport.read_small_assets(record)
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    paper_receipt = helper.receipt("phase-v2830-dynamic-comparison-paper-paper")
    assert base.read(paper_receipt)["git_readback"]["commit"] == "68e492678df079bf56b67103114a09032ecc95e7"
    inherited = dict(base.read(PARENT / "SOURCE_READBACK.json")["files"])
    parents = [PARENT / "SUMMARY/drive/RESULT.json", ORIGINAL / "ASSIGNMENTS.json",
               ORIGINAL / "QUEUE.once", original_failure, ORIGINAL / "SOURCE_TRANSPORT_FAILURE/dispatch.console",
               sealed, restored, *(SEALED / "PRECLAIM_FAILURE_01").iterdir()]
    old_commit = "990fbf67d0813d5cfa3e558766720cf367d8220d"
    for name in (ORIGINAL / "ASSIGNMENTS.json", ORIGINAL / "QUEUE.once", original_failure):
        data = record.transport.run(["git", "show", f"{old_commit}:{name.relative_to(ROOT)}"]).stdout
        assert data == name.read_bytes()
    plan = base.read(ORIGINAL / "ASSIGNMENTS.json")
    assert set(plan) == {"rp-ccr", "rpp", "dwa", "mppi"}
    assert [method for method, row in plan.items() if row["screen_eligibility"] == "eligible"] == ["rpp"]
    case = plan["rpp"]["layout"]
    assert case == prior.CASE
    ledger = base.read(parents[0])["layouts"][case]
    assert all(ledger[row["method"]] == row["prior"] for row in plan.values())

    drive = PARENT / case / "rpp/drive"
    audited = [drive / (name + ".json") for name in ("RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")]
    tape = [drive / "vehicle" / name for name in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
            "BODY_COMMANDS.json", "CONTACTS.json.gz", "SENSORS.json.gz")]
    bindings = (
        (helper.receipt(prior.PARENT_WAVE + "-summary"), [parents[0], PARENT / "SOURCE_READBACK.json"], []),
        (helper.receipt(prior.PARENT_WAVE + "-north-rpp"), audited, tape),
        (helper.receipt("phase-v2792-static-shared-terminal-screen-readout"),
         [prior.SCREEN / "PROTOCOL.md", prior.SCREEN / "run.py"], []),
        (helper.receipt("phase-v2657-staggered-rpccr-terminal-screen-readout"),
         [prior.BANK_DIR / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")], []),
    )
    # These are independent authenticated reads of already sealed releases.
    with ThreadPoolExecutor(max_workers=2) as executor:
        reads = [executor.submit(verify, base, indexer, token, receipt, [*items, *raw], release_only=raw)
                 for receipt, items, raw in bindings]
        for read in reads:
            for name, digest in read.result().items():
                assert inherited.setdefault(name, digest) == digest, name

    assert all(base.read(path)["passed"] for path in audited)
    row = plan["rpp"]["prior"]
    assert all(row[key] == value for key, value in base.read(audited[0]).items())
    assert row["bad_contacts"] == row["replay_error"] == 0 and row["stop_native"] == 2200
    assert base.read(audited[1])["replay_native"] == row["physical_steps"]
    assert BANK.SPEEDS == (.04, -.04, .06) and BANK.DURATIONS == (160, 320, 480, 640)
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    with base.locks():
        assert "V2834" in (ROOT / "REVIEW_PENDING").read_text()
    print("Verified original inputs, four Release indexes and Git-bound members.", flush=True)
    once, owner, frozen = (OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    assert time.monotonic() - elapsed_from < 640
    with once.open("x") as marker:
        marker.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    assignment = OUT / "ASSIGNMENTS.json"
    record.save(assignment, (ORIGINAL / "ASSIGNMENTS.json").read_bytes())
    sources = [*parents, *(item[0] for item in bindings), once, assignment, paper_receipt,
               OUT / "DISPATCH.json", TRANSPORT,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Freeze the single unused north terminal screen", frozen, inherited)
    gate = ROOT / "REVIEW_PENDING"
    held = OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert "V2834" in gate.read_text() and not held.exists()
        assert time.monotonic() - elapsed_from < 770
        gate.rename(held)
    print("Source readback passed. Dispatching the one CPU2 saved-root screen.", flush=True)
    try:
        console = helper.invoke(base, "saved", "screen", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    scope = result.parent
    if not scope.is_dir():
        scope.mkdir()
    terminal = result if result.is_file() else scope / "FAILURE.json"
    if not terminal.is_file():
        record.save(terminal, record.transport.encoded({"terminal_record_present": False}))
    tag = WAVE + "-readout"
    remote_proof = helper.receipt(tag)
    published = [*sources, frozen, owner, console, terminal]
    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Phase static saved-root prediction. Original measured outcomes and formal denominators are preserved."
        return base.transport_api(route, value=value)
    with base.locks():
        record.transport.api = scoped
        try:
            record.sync(published, "Record the north staggered saved-root terminal screen")
            record.archive(OUT, tag + "-20261206", extra=published)
        finally:
            record.transport.api = base.transport_api
    verify(base, indexer, token, remote_proof, [terminal])
    data = base.read(result)
    assert data["completed"] and set(data["entries"]) == set(plan)
    assert data["new_vehicle_steps"] == data["new_native_queries"] == data["new_physical_replay_steps"] == 0
    assert data["new_formal_assignments"] == 0
    screen = data["entries"]["rpp"]["screen"]
    if screen["screen_disposition"] == "completed":
        assert len(screen["attempts"]) == 12
    else:
        assert screen["screen_disposition"] in ("root_not_stopped", "standalone_brake_refused")
        assert not screen["attempts"]
    print(f"Verified screen disposition: {screen['screen_disposition']}.", flush=True)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
