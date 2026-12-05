"""Bind the measured four-cell A1 evidence and archive the attribution."""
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
WAVE = "phase-v2461-a-observation-geometry-binding"
CASE = "visible_crossing_A"
ARMS = ("stationary", "active")
PARENT = RUNS / "v2439_a_causal_paired_navigation"
CELLS = (
    ("p1-s06", RUNS / "v2450_a_bounded_causal_timing_transfer",
     "phase-v2450-a-bounded-causal-timing-transfer", (3750, 4000)),
    ("p2-s06", RUNS / "v2452_a_causal_phase_seed_cross/p2-s06",
     "phase-v2452-a-causal-phase-seed-cross-p2-s06", (3750,)),
    ("p1-s07", RUNS / "v2452_a_causal_phase_seed_cross/p1-s07",
     "phase-v2452-a-causal-phase-seed-cross-p1-s07", (3750, 4000)),
    ("p2-s07", RUNS / "v2454_a_causal_phase_seed_last_cell/p2-s07",
     "phase-v2454-a-causal-phase-seed-last-cell-p2-s07", (3750,)),
)


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def wait_for_vehicle_queue():
    previous = RUNS / "v2460_a_second_start_causal_binding/QUEUE_EXIT"
    deadline = time.monotonic() + 1350
    while not previous.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet",
            "phase-v2460-a-second-start-causal-binding"]).returncode == 0
        time.sleep(8)
    assert previous.read_text().strip() == "0"
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(previous.parent)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_for_vehicle_queue()
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transfer = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "A1 archived actor-envelope and vehicle-path attribution. No new physical run."
        return api(route, value=value)

    base.transport_api = describe
    record.transport.api = describe
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    source = [once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    source += [EXP / name for name in (
        "v2450_a_bounded_causal_timing_transfer/continuation.py", "v2439_a_causal_paired_navigation/run.py",
        "v2437_a_causal_full_ray_history/screen.py", "v2424_exact_ray_observation_support/rays.py",
        "v2352_online_entry_trace_validation/screen.py", "v2385_shifted_certificates_attribution/screen.py",
    )]
    inherited = {}
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    for label, folder, tag, _ in CELLS:
        for arm in ARMS:
            receipt = helper.receipt(f"{tag}-{arm}-physical")
            source.append(receipt)
            index = indexer.indexed_members(base, receipt, token)
            directory = folder / arm
            drive = directory / CASE / "NAVIGATE/drive"
            for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                         "TRAJECTORY_AUDIT.json", "PAIR_ENTRY_AUDIT.json", "ACTIVE_OBSERVATION.jsonl"):
                path = drive / name
                binder.bound_git(base, path, receipt)
                if name.endswith("_AUDIT.json") or name == "REPLAY.json":
                    assert base.read(path)["passed"]
                source.append(path)
            for path in [
                directory / "REGISTERED_CERTIFICATES.json", directory / "CANDIDATE_TASKS.json",
                *(drive / "vehicle" / name for name in (
                    "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "BODY_COMMANDS.json", "SETUP.json")),
            ]:
                relative = str(path.relative_to(ROOT))
                assert binder.digest(record, path) == index[relative], (label, arm, relative)
                inherited[relative] = index[relative]
    proof = OUT / "SOURCE_READBACK.json"
    transfer.git_scope(base, record, source, "Freeze the A1 actor-envelope and ego-path attribution", proof, inherited)
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        console = helper.invoke(base, "frozen", "compute", 720)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    output = OUT / "drive/RESULT.json"
    owner = OUT / "OWNED_CHILD"
    receipt = helper.publish(base, "readout", OUT, [
        *source, proof, console, *([owner] if owner.is_file() else []),
    ])
    binder.bound_git(base, output, receipt)
    assert base.read(output)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
