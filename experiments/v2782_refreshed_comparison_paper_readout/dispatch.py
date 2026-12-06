"""Integrate the south continuations and controlled west follow-ups once."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

from paper import edited, inventory, status_counts


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2779_south_refreshed_five_arm"
WEST_SPEED = RUNS / "v2780_west_certified_speed_continuation"
WEST_MPPI = RUNS / "v2781_west_mppi_shared_wait_continuation"
PARENT_WAVE = "phase-v2779-south-refreshed-five-arm"
SPEED_WAVE = "phase-v2780-west-certified-speed-continuation"
MPPI_WAVE = "phase-v2781-west-mppi-shared-wait-continuation"
WAVE = "phase-v2782-refreshed-comparison-paper-readout"
WORKING = ROOT / "docs/paper_ras/working_20261126"
PAPER = WORKING / "MANUSCRIPT.md"
SUPPLEMENT = WORKING / "REFRESHED_COMPARISON_REPRODUCIBILITY_20261207.md"
FIGURE = WORKING / "figures/south_positive_refresh_continuation.svg"
ARMS = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
TERMINAL = ("strict_arrival", "safety_refusal", "other_nonarrival")
CTL = ["systemctl", "--user"]


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 54400
    while any(subprocess.run([*CTL, "is-active", "--quiet", unit]).returncode == 0 for unit in (PARENT_WAVE, SPEED_WAVE, MPPI_WAVE)):
        assert time.monotonic() < deadline, "the south and west execution scopes did not close in time"
        time.sleep(8)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(PARENT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    renderer = load(EXP / "v2776_west_and_south_paper_readout/paper.py")
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "paper.py", "render.py")]
    archives = {}

    def bind(label, tag, *paths):
        receipt = helper.receipt(tag)
        index = indexer.indexed_members(base, receipt, token)
        attestation = base.read(receipt)
        for path in paths:
            proof = binder.bound_git(base, path, receipt)
            name = str(path.relative_to(ROOT))
            assert index[name] == proof["git_readback"]["files"][name], name
        sources.extend((receipt, *paths))
        archives[label] = {"release": attestation["release"], "release_id": attestation["release_id"],
                           "commit": attestation["git_readback"]["commit"]}
        return index

    prior_figure = WORKING / "figures/west_negative_stop_continuation.svg"
    bind("Prior manuscript", "phase-v2776-west-and-south-paper-readout-readout", PAPER, prior_figure)
    preview = RUNS / "v2776_figure_visual_review.png"
    with base.locks():
        if preview.exists():
            assert preview.is_file() and not preview.is_symlink()
            assert binder.digest(record, preview) == "5f239416a085669e3b66b42b9170e17f6f9a7fb304b495dfb99681d4356ad49e"
            preview.unlink()
    original = PAPER.read_text()
    prior_commit = archives["Prior manuscript"]["commit"]
    assert PAPER.read_bytes() == subprocess.check_output(["git", "show", f"{prior_commit}:{PAPER.relative_to(ROOT)}"])

    initial = RUNS / "v2775_south_refresh_audit_recovery/drive"
    bind("South refreshed root and recovered causal audit", "phase-v2775-south-refresh-audit-recovery-readout",
         *(initial / name for name in ("RESULT.json", "METHOD_SCREEN.json", "TRAJECTORY_AUDIT.json")))
    assert len(base.read(initial / "RESULT.json")["eligible"]) == len(ARMS)
    assert base.read(initial / "TRAJECTORY_AUDIT.json")["passed"]

    west_speed = {"verified": False}
    speed_ledger = WEST_SPEED / "SUMMARY/drive/RESULT.json"
    if speed_ledger.is_file():
        bind("West matched certified-speed ledger", SPEED_WAVE + "-summary", speed_ledger)
        speed = base.read(speed_ledger)
        assert set(speed["arms"]) == {"rp-ccr", "rp-ccr-axis"} and speed["matched_prefix_native"] == 6025
        for label, arm in speed["arms"].items():
            scope = WEST_SPEED / label / "drive"
            if arm["classification"] == "unexecuted":
                continue
            endpoint = scope / "RESULT.json"
            if endpoint.is_file():
                bind("West certified speed " + arm["method"], SPEED_WAVE + "-" + label, endpoint,
                     scope / "SPEED_SELECTION.json", scope / "REPLAY.json", scope / "INDEPENDENT_AUDIT.json",
                     scope / "TRAJECTORY_AUDIT.json")
                assert base.read(scope / "SPEED_SELECTION.json") == arm["speed_selection"]
            else:
                assert arm["classification"] == "technical_censor"
                bind("West certified speed " + arm["method"], SPEED_WAVE + "-" + label, scope / "FAILURE.json")
        west_speed = {"verified": True, **speed}
    west_mppi = {"verified": False}
    mppi = WEST_MPPI / "mppi/drive"
    if (mppi / "RESULT.json").is_file():
        bind("West exact post-wait MPPI continuation", MPPI_WAVE + "-mppi",
             *(mppi / name for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")))
        outcome = base.read(mppi / "RESULT.json")
        assert outcome["matched_prefix_native"] == 7525 and outcome["stop_native"] == 2200
        assert all(base.read(mppi / name)["passed"] for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"))
        west_mppi = {"verified": True, "outcome": outcome}
    elif (mppi / "FAILURE.json").is_file():
        bind("West post-wait MPPI technical disposition", MPPI_WAVE + "-mppi", mppi / "FAILURE.json")

    ledger, plan, manifest = (PARENT / name for name in ("SUMMARY/drive/RESULT.json", "ASSIGNMENTS.json", "SOURCE_READBACK.json"))
    bind("South complete five-arm ledger", PARENT_WAVE + "-summary",
         ledger, plan, manifest, PARENT / "QUEUE.once", PARENT / "OWNED_CHILD")
    registration = base.read(plan)
    recorded = base.read(ledger)
    arms = recorded["arms"]
    assert registration["order"] == list(ARMS) and set(arms) == set(ARMS)
    root = recorded["matched_prefix_native"]
    assert root == registration["common_prefix_native"] == 8300
    frozen = base.read(manifest)
    task = RUNS / "v2738_supplemental_dynamic_zero" / registration["arms"]["rp-ccr"][0] / "TASK.json"
    assert binder.digest(record, task) == frozen["files"][str(task.relative_to(ROOT))]
    sources.append(task)
    goal = base.read(task)
    traces, hashes = {}, {}
    for label in ARMS:
        arm = arms[label]
        assert [arm["phase"], arm["method"]] == registration["arms"][label]
        drive = PARENT / label / "drive"
        event = arm["classification"]
        if event == "unexecuted":
            assert not drive.is_dir()
            continue
        result = drive / "RESULT.json"
        tag = PARENT_WAVE + "-" + label
        if not result.is_file():
            assert event == "technical_censor"
            failure = drive / "FAILURE.json"
            bind(arm["method"], tag, failure)
            assert arm["failure"] == base.read(failure)
            continue
        audited = [drive / name for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")]
        index = bind(arm["method"], tag, result, *audited)
        assert arm["release_id"] == archives[arm["method"]]["release_id"]
        assert all(arm[key] == value for key, value in base.read(result).items())
        if event not in TERMINAL:
            continue
        assert all(base.read(path)["passed"] for path in audited)
        replay, physical, audit = (base.read(path) for path in audited)
        assert replay["replay_native"] == arm["physical_steps"] and replay["maximum_qpos_qvel_ctrl_mocap_error"] == 0
        assert physical["minimum_clearance_m"] >= .15 and physical["bad_contacts"] == 0
        assert audit["complete_stop_native"] == 2200 and audit["matched_prefix_native"] == root
        assert audit["maximum_actor_coverage_gap_m"] <= 1e-7 and audit["minimum_physical_reserve_m"] >= 0
        assert arm["physical_steps"] == root + arm["movement_native"] + 500 * arm["causal_wait_blocks"] + 2200
        trace = drive / "vehicle/NATIVE_TRACE.npz"
        paths = [trace]
        if label in ARMS[:2]:
            paths.extend(drive / name for name in ("vehicle/INITIAL_STATE.npz", "vehicle/SENSORS.json.gz",
                                                  "vehicle/CONTACTS.json.gz", "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl"))
        for path in paths:
            name = str(path.relative_to(ROOT))
            assert binder.digest(record, path) == index[name], name
            hashes[name] = index[name]
        traces[label] = str(trace.relative_to(ROOT))

    assert not SUPPLEMENT.exists() and not FIGURE.exists()
    once, inputs, owner = (OUT / name for name in ("QUEUE.once", "INPUTS.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    plotted = {"root": root, "goal": goal["goal_xy"], "goal_radius": goal["pose_stop_radius_m"], "arms": arms,
               "traces": traces, "hashes": hashes, "west_speed": west_speed, "west_mppi": west_mppi,
               "archives": archives, "provenance": {"parent": str(PARENT)}}
    record.save(inputs, record.transport.encoded(plotted))
    unit = WAVE + "-figure"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "render.py")], check=True)
    pid = subprocess.run([*CTL, "show", unit, "-p", "MainPID", "--value"], text=True, capture_output=True).stdout.strip()
    stat = Path(f"/proc/{pid}/stat")
    identity = ""
    if pid.isdecimal() and stat.is_file():
        start = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        identity = f"{unit} {pid} {start} {boot}\n"
    record.save(owner, identity.encode())
    while subprocess.run([*CTL, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "figure.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    svg = (OUT / "drive/REFRESHED_ROOT.svg").read_bytes()
    matched = OUT / "drive/MATCHED_ADMISSION.json"
    analysis = base.read(matched)
    assert b"<svg" in svg and b"Measured clearance (m)" in svg

    revised = edited(original, plotted, analysis, renderer, ARMS)
    assert PAPER.read_text() == original
    record.save(FIGURE, svg)
    record.save(SUPPLEMENT, inventory(plotted, analysis, renderer, ARMS).encode())
    draft = OUT / "MANUSCRIPT.next"
    record.save(draft, revised.encode())
    draft.replace(PAPER)
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({
        "counts": status_counts(arms, renderer.DISPOSITIONS), "west_speed_verified": west_speed["verified"],
        "west_mppi_verified": west_mppi["verified"], "prior_manuscript_commit": prior_commit,
        "new_vehicle_steps": 0, "new_solver_queries": 0,
    }))
    sources.extend((EXP / "v2776_west_and_south_paper_readout/paper.py", EXP / "v2776_west_and_south_paper_readout/render.py",
                    EXP / "v2767_refreshed_north_paper_readout/figure.py",
                    EXP / "v2751_supplemental_matched_bound_readout/screen.py",
                    EXP / "v2735_dynamic_layout_transfer_readout/render.py"))
    paths = sorted({*sources, once, inputs, owner, console, result, matched, PAPER, SUPPLEMENT, FIGURE})
    tag = WAVE + "-readout"

    def release_api(route, *, value=None):
        if route == f"{record.API}/releases" and value is not None:
            value["body"] = "Evidence-linked south continuation figure, manuscript and controlled west follow-up inventory."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync(paths, "Integrate audited south continuations and controlled west follow-ups")
        record.transport.api = release_api
        try:
            record.archive(OUT, tag + "-20261206", extra=paths)
        finally:
            record.transport.api = base.transport_api
    bind("Follow-up manuscript", tag, PAPER, SUPPLEMENT, FIGURE, result, matched)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
