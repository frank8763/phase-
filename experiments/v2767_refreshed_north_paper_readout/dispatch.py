"""Verify the completed continuation, render its figure and archive the paper."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

from paper import TERMINAL, counts, reproduction, revised


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2766_refreshed_north_five_arm"
PARENT_WAVE = "phase-v2766-refreshed-north-five-arm"
WAVE = "phase-v2767-refreshed-north-paper-readout"
WORKING = ROOT / "docs/paper_ras/working_20261126"
PAPER = WORKING / "MANUSCRIPT.md"
SUPPLEMENT = WORKING / "REFRESHED_ROOT_REPRODUCIBILITY_20261207.md"
FIGURE = WORKING / "figures/north_offset_refreshed_root.svg"
ARMS = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
CTL = ["systemctl", "--user"]


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def root_witness(files):
    candidates = []
    for path in files:
        with path.open() as stream:
            candidates.append([r for r in map(json.loads, stream) if r.get("kind") == "candidate" and r.get("motion_native") == 80])
    (full,), (axis,) = candidates
    assert full["native"] == axis["native"] == 8300 and full["requests_sha256"] == axis["requests_sha256"]
    assert all(full["proof"][key] == axis["proof"][key] for key in ("pose_sha256", "controls_sha256", "static_lower_m", "legal"))
    assert full["proof"]["admitted"] and not axis["proof"]["admitted"]
    lower, higher = axis["proof"]["actor_lower_m"], full["proof"]["actor_lower_m"]
    assert lower < 0.24353421020226934 <= higher
    return {"duration": 80, "full_m": higher, "axis_m": lower, "request_sha256": full["requests_sha256"]}


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 15900
    while subprocess.run([*CTL, "is-active", "--quiet", PARENT_WAVE]).returncode == 0:
        assert time.monotonic() < deadline, "the five-arm queue did not close in time"
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "paper.py", "figure.py")]
    archives = {}

    def bind(label, tag, *paths):
        receipt = helper.receipt(tag)
        index = indexer.indexed_members(base, receipt, token)
        proof = base.read(receipt)
        for path in paths:
            verified = binder.bound_git(base, path, receipt)
            key = str(path.relative_to(ROOT))
            assert index[key] == verified["git_readback"]["files"][key], key
        sources.extend((receipt, *paths))
        archives[label] = {"release": proof["release"], "release_id": proof["release_id"],
                           "commit": proof["git_readback"]["commit"]}
        return index

    prior = "v2762_certified_speed_paper_readout"
    bind("Prior manuscript and speed rule", "phase-v2762-certified-speed-paper-readout-readout",
         PAPER, RUNS / prior / "drive/RESULT.json")
    original = PAPER.read_text()
    prior_commit = archives["Prior manuscript and speed rule"]["commit"]
    assert PAPER.read_bytes() == subprocess.check_output(["git", "show", f"{prior_commit}:{PAPER.relative_to(ROOT)}"])
    bind("Matched speed admission", "phase-v2763-certified-speed-matched-admission-readout",
         WORKING / "SPEED_ADMISSION_EVIDENCE_20261207.md")
    old = RUNS / "v2758_pilot_positive_stopped_root_screen" / "drive/RESULT.json"
    bind("Screen at step 6,100", "phase-v2758-pilot-positive-stopped-root-screen-readout", old)
    old_root = base.read(old)["roots"]["positive-rp-ccr"]
    assert old_root["root_native"] == 6100 and not any(row["eligible"] for row in old_root["methods"].values())
    refresh = RUNS / "v2761_north_positive_causal_refresh/drive"
    bind("Original stationary refresh", "phase-v2761-north-positive-causal-refresh-readout",
         *(refresh / name for name in ("FAILURE.json", "REFRESH_AUTHORITY.json", "REPLAY.json", "INDEPENDENT_AUDIT.json")))
    causal = RUNS / "v2764_stationary_refresh_audit_recovery/drive/TRAJECTORY_AUDIT.json"
    bind("Independent causal recovery audit", "phase-v2764-stationary-refresh-audit-recovery-readout", causal)
    assert base.read(causal)["passed"] and base.read(causal)["new_lidar_packets"] == 440
    new = RUNS / "v2765_refreshed_root_native_entry"
    files = [new / label / "CANDIDATES.jsonl" for label in ARMS[:2]]
    bind("Screen at step 8,300", "phase-v2765-refreshed-root-native-entry-readout", *files, new / "drive/RESULT.json")
    assert base.read(new / "drive/RESULT.json")["eligible"] == ["RP-CCR", "RPP", "DWA", "MPPI"]
    witness = root_witness(files)
    ledger, plan, freeze = (PARENT / name for name in ("SUMMARY/drive/RESULT.json", "ASSIGNMENTS.json", "SOURCE_READBACK.json"))
    bind("Five-arm continuation ledger", PARENT_WAVE + "-summary", ledger, plan, freeze, PARENT / "QUEUE.once", PARENT / "OWNED_CHILD")
    config = base.read(plan)
    data = base.read(ledger)
    assert config["order"] == list(ARMS) and data["matched_prefix_native"] == config["common_prefix_native"] == 8300
    arms = data["arms"]
    assert set(arms) == set(ARMS)
    freeze_info = base.read(freeze)
    task = RUNS / "v2738_supplemental_dynamic_zero" / config["arms"]["rp-ccr"][0] / "TASK.json"
    key = str(task.relative_to(ROOT))
    assert binder.digest(record, task) == freeze_info["files"][key]
    sources.append(task)
    public = base.read(task)
    traces, hashes, audits = {}, {}, {}
    for label in ARMS:
        row = arms[label]
        assert [row["phase"], row["method"]] == config["arms"][label]
        scope = PARENT / label / "drive"
        disposition = row["classification"]
        if disposition == "unexecuted":
            assert not scope.exists()
            continue
        tag = f"{PARENT_WAVE}-{label}"
        result, failure = scope / "RESULT.json", scope / "FAILURE.json"
        if not result.exists():
            assert disposition == "technical_censor"
            bind(row["method"], tag, failure)
            assert row["failure"] == base.read(failure)
            continue
        papers = [scope / name for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")]
        index = bind(row["method"], tag, result, *papers)
        record_result = base.read(result)
        assert row["release_id"] == archives[row["method"]]["release_id"]
        assert all(row[key] == value for key, value in record_result.items())
        if disposition not in TERMINAL:
            continue
        replay, independent, trajectory = (base.read(path) for path in papers)
        assert all(audit["passed"] for audit in (replay, independent, trajectory))
        assert replay["replay_native"] == row["physical_steps"] and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0
        assert independent["bad_contacts"] == 0 and independent["minimum_clearance_m"] >= .15
        assert trajectory["complete_stop_native"] == 2200 and trajectory["matched_prefix_native"] == 8300
        assert row["physical_steps"] == 8300 + row["movement_native"] + 500 * row["causal_wait_blocks"] + 2200
        assert trajectory["maximum_actor_coverage_gap_m"] <= 1e-7 and trajectory["minimum_physical_reserve_m"] >= 0
        audits[label] = {"replay_native": replay["replay_native"], "minimum_physical_reserve_m": trajectory["minimum_physical_reserve_m"]}
        trace = scope / "vehicle/NATIVE_TRACE.npz"
        key = str(trace.relative_to(ROOT))
        assert binder.digest(record, trace) == index[key]
        traces[label], hashes[key] = key, index[key]

    assert not SUPPLEMENT.exists() and not FIGURE.exists()
    once, inputs, owner = (OUT / name for name in ("QUEUE.once", "INPUTS.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    data = {"root": 8300, "goal": public["goal_xy"], "goal_radius": public["pose_stop_radius_m"], "arms": arms,
            "audits": audits, "source_commit": freeze_info["commit"], "archives": archives,
            "witness": witness, "traces": traces, "hashes": hashes}
    record.save(inputs, record.transport.encoded(data))
    unit = WAVE + "-figure"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "figure.py")], check=True)
    pid = subprocess.run([*CTL, "show", unit, "-p", "MainPID", "--value"], text=True, capture_output=True).stdout.strip()
    stat = Path(f"/proc/{pid}/stat")
    ownership = ""
    if pid.isdecimal() and stat.is_file():
        started = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        ownership = f"{unit} {pid} {started} {boot}\n"
    record.save(owner, ownership.encode())
    while subprocess.run([*CTL, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "figure.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    draw = (OUT / "drive/REFRESHED_ROOT.svg").read_bytes()
    assert b"<svg" in draw and b"Measured clearance (m)" in draw

    revision = revised(original, data, ARMS).encode()
    assert PAPER.read_text() == original
    record.save(FIGURE, draw)
    record.save(SUPPLEMENT, reproduction(data, ARMS).encode())
    temporary = OUT / "MANUSCRIPT.next"
    record.save(temporary, revision)
    temporary.replace(PAPER)
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({"counts": counts(arms), "prior_manuscript_commit": prior_commit,
                                                  "new_model_steps": 0, "new_solver_queries": 0, "registered_arms": ARMS}))
    paths = sorted({*sources, once, inputs, owner, console, PAPER, FIGURE, SUPPLEMENT, result})
    tag = WAVE + "-readout"

    def release_api(route, *, value=None):
        if route == f"{record.API}/releases" and value is not None:
            value["body"] = "Five-arm development continuation from the common audited north offset refreshed root."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync(paths, "Integrate the north offset refreshed-root comparison and replay figure")
        record.transport.api = release_api
        try:
            record.archive(OUT, tag + "-20261206", extra=paths)
        finally:
            record.transport.api = base.transport_api
    bind("New manuscript", tag, result, PAPER, FIGURE, SUPPLEMENT)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
