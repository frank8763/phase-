"""Read the sealed east comparison, integrate the paper and verify its archive."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time
from xml.etree import ElementTree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PARENT = RUNS / "v2798_east_refreshed_five_arm"
PARENT_WAVE = "phase-v2798-east-refreshed-five-arm"
WAVE = "phase-v2800-east-refreshed-paper-radius"
FAILED_READOUT = "v2799_east_refreshed_paper_readout"
WORK = ROOT / "docs/paper_ras/working_20261126"
PAPER = WORK / "MANUSCRIPT.md"
INVENTORY = WORK / "EAST_DYNAMIC_REFRESH_REPRODUCIBILITY_20261207.md"
FIGURE = WORK / "figures/east_positive_refreshed_root.svg"
FIGURE_SOURCE = EXP / "v2767_refreshed_north_paper_readout/figure.py"
ARMS = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
ROOT_NATIVE = 8255
PREDICTION_FLOOR = 0.24353421020226934
STRICT_DISTANCE_M, STRICT_HEADING_RAD = .45, .15
CTL = ["systemctl", "--user"]


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


paper_output = load(EXP / FAILED_READOUT / "paper.py")
TERMINAL = paper_output.TERMINAL


def root_request(path):
    with path.open() as log:
        request, = (row for row in map(json.loads, log)
                    if row.get("native") == ROOT_NATIVE and row["kind"] == "candidate" and row.get("motion_native") == 80)
    return request


def matched_witness():
    full, axis = (root_request(PARENT / label / "drive/DECISIONS.jsonl") for label in ARMS[:2])
    assert full["requests_sha256"] == axis["requests_sha256"]
    high, low = full["proof"], axis["proof"]
    assert all(high[key] == low[key] for key in ("pose_sha256", "controls_sha256", "static_lower_m", "predicted_steps", "legal"))
    assert high["admitted"] and not low["admitted"]
    assert low["actor_lower_m"] < PREDICTION_FLOOR <= high["actor_lower_m"]
    return {"duration": 80, "request_sha256": full["requests_sha256"], "full_m": high["actor_lower_m"],
            "axis_m": low["actor_lower_m"]}


def plot():
    unit = WAVE + "-figure"
    command = [str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
               "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "render.py")]
    subprocess.run(command, check=True)
    pid = subprocess.check_output([*CTL, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    owner = OUT / "OWNED_CHILD"
    proc = Path(f"/proc/{pid}/stat")
    identity = ""
    if pid.isdecimal() and proc.is_file():
        ticks = proc.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        identity = f"{unit} {pid} {ticks} {boot}\n"
    owner.write_text(identity)
    while subprocess.run([*CTL, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "figure.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    output = OUT / "drive/REFRESHED_ROOT.svg"
    elements = ElementTree.parse(output).getroot()
    assert elements.tag.endswith("svg") and elements.attrib.get("viewBox")
    assert "Measured clearance (m)" in output.read_text()
    return output, owner, console


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 120
    while subprocess.run([*CTL, "is-active", "--quiet", PARENT_WAVE]).returncode == 0:
        if time.monotonic() >= deadline:
            raise TimeoutError("East comparison still owns the queue")
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    record = base.record
    record.transport.api = base.transport_api
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    sources, archives = [], {}

    def bind(label, tag, paths, release_only=()):
        receipt = helper.receipt(tag)
        proof = base.read(receipt)
        hashes = verify(base, indexer, token, receipt, paths, release_only=release_only)
        archives[label] = {"commit": proof["git_readback"]["commit"], "release": proof["release"],
                           "release_id": proof["release_id"]}
        sources.extend((receipt, *(path for path in paths if path not in release_only)))
        return hashes

    old_out = RUNS / FAILED_READOUT
    assert (old_out / "QUEUE_EXIT").read_text().strip() == "1"
    assert not (old_out / "QUEUE.once").exists()
    console = old_out / "DISPATCH.console"
    assert 'assert goal["pose_stop_radius_m"] == .45' in console.read_text()
    original_evidence = OUT / "ORIGINAL_PAPER_EXIT"
    failure = original_evidence / "drive/FAILURE.json"
    failure.parent.mkdir(parents=True)
    record.save(failure, record.transport.encoded({"stage": "paper_radius_binding", "exit_code": 1,
        "once_claimed": False, "vehicle_steps": 0, "manuscript_edited": False}))
    prior_code = [EXP / FAILED_READOUT / leaf for leaf in ("PROTOCOL.md", "dispatch.py", "paper.py", "render.py")]
    helper.publish(base, "original-exit", original_evidence, [old_out / "QUEUE_EXIT", console, *prior_code])
    bind("Original paper binding error", WAVE + "-original-exit", [failure, console, old_out / "QUEUE_EXIT", *prior_code])

    bind("Prior manuscript", "phase-v2795-east-static-correction-paper-readout", [PAPER])
    original = PAPER.read_bytes()
    bind("Prior measured east pair", "phase-v2734-east-dynamic-paired-transfer-summary",
         [RUNS / "v2734_east_dynamic_paired_transfer/SUMMARY/drive/RESULT.json"])
    bind("North refreshed comparison", "phase-v2766-refreshed-north-five-arm-summary",
         [RUNS / "v2766_refreshed_north_five_arm/SUMMARY/drive/RESULT.json"])
    refresh = RUNS / "v2796_east_dynamic_stationary_refresh/drive"
    bind("East stationary refresh and original screen error", "phase-v2796-east-dynamic-stationary-refresh-readout",
         [refresh / name for name in ("RESULT.json", "FAILURE.json", "REPLAY.json", "TRAJECTORY_AUDIT.json")])
    screen = RUNS / "v2797_east_refreshed_native_screen/drive/RESULT.json"
    bind("East refreshed endpoint screen", "phase-v2797-east-refreshed-native-screen-readout", [screen])
    ledger, plan, frozen = (PARENT / path for path in ("SUMMARY/drive/RESULT.json", "ASSIGNMENTS.json", "SOURCE_READBACK.json"))
    bind("East five-arm ledger", PARENT_WAVE + "-summary", [ledger, plan, frozen, PARENT / "QUEUE.once", PARENT / "OWNED_CHILD"])
    schedule, summary, freeze = map(base.read, (plan, ledger, frozen))
    assert schedule["order"] == list(ARMS) and schedule["common_prefix_native"] == summary["matched_prefix_native"] == ROOT_NATIVE
    assert schedule["new_formal_assignments"] == summary["new_formal_assignments"] == 0
    arms = summary["arms"]
    assert arms.keys() == schedule["arms"].keys() == set(ARMS)
    phase = schedule["arms"]["rp-ccr"][0]
    task = RUNS / "v2731_new_layout_dynamic_zero" / phase / "TASK.json"
    task_key = str(task.relative_to(ROOT))
    assert record.transport.sha(task.read_bytes()) == freeze["files"][task_key]
    goal = base.read(task)
    classifier = EXP / "v2734_east_dynamic_paired_transfer/run.py"
    classifier_key = str(classifier.relative_to(ROOT))
    assert record.transport.sha(classifier.read_bytes()) == freeze["files"][classifier_key]
    assert "if distance <= .45 and heading <= .15" in classifier.read_text()
    assert goal["pose_stop_radius_m"] == .34
    audits, traces, hashes = {}, {}, {}
    for label in ARMS:
        row = arms[label]
        assert [row["phase"], row["method"]] == schedule["arms"][label]
        status, drive = row["classification"], PARENT / label / "drive"
        if status == "unexecuted":
            assert not drive.exists()
            continue
        result = drive / "RESULT.json"
        tag = f"{PARENT_WAVE}-{label}"
        if not result.exists():
            assert status == "technical_censor" and row["failure"] == base.read(drive / "FAILURE.json")
            bind(row["method"], tag, [drive / "FAILURE.json"])
            continue
        replay, physical, causal = (drive / name for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"))
        trace = drive / "vehicle/NATIVE_TRACE.npz"
        evidence = [result, replay, physical, causal, drive / "DECISIONS.jsonl", drive / "NATIVE_REPLIES.jsonl"]
        hashes.update(bind(row["method"], tag, [*evidence, trace], release_only=(trace,)))
        assert row["release_id"] == archives[row["method"]]["release_id"]
        assert all(row[key] == value for key, value in base.read(result).items())
        if status not in TERMINAL:
            continue
        pose_pass = row["terminal_distance_m"] <= STRICT_DISTANCE_M and row["terminal_heading_error_rad"] <= STRICT_HEADING_RAD
        assert pose_pass == (status == "strict_arrival") and row["terminal_speed_m_s"] <= .03
        replay, physical, causal = map(base.read, (replay, physical, causal))
        assert all(audit["passed"] for audit in (replay, physical, causal))
        assert row["physical_steps"] == replay["replay_native"] == ROOT_NATIVE + row["movement_native"] + 500 * row["causal_wait_blocks"] + 2200
        assert row["stop_native"] == causal["complete_stop_native"] == 2200 and causal["matched_prefix_native"] == ROOT_NATIVE
        assert row["bad_contacts"] == row["replay_error"] == causal["maximum_actuator_error"] == 0
        assert row["minimum_clearance_m"] == physical["minimum_clearance_m"] and row["minimum_clearance_m"] >= .15
        assert causal["maximum_actor_coverage_gap_m"] <= 1e-7 and causal["minimum_physical_reserve_m"] >= 0
        audits[label] = {"replay_native": replay["replay_native"], "minimum_physical_reserve_m": causal["minimum_physical_reserve_m"]}
        traces[label] = str(trace.relative_to(ROOT))

    witness = matched_witness()
    total = paper_output.counts(arms)
    data = {"root": ROOT_NATIVE, "goal": goal["goal_xy"], "goal_radius": STRICT_DISTANCE_M,
            "reference_stop_radius_m": goal["pose_stop_radius_m"], "strict_heading_error_rad": STRICT_HEADING_RAD,
            "arms": arms, "audits": audits, "archives": archives, "source_commit": freeze["commit"],
            "witness": witness, "traces": traces, "hashes": hashes}
    assert not FIGURE.exists() and not INVENTORY.exists()
    paper = original.decode()
    marker = "## 7. Discussion"
    assert paper.count(marker) == 1 and "### 6.16" not in paper
    section = paper_output.section(data, ARMS, INVENTORY.name)
    previous_scope = ", ".join(f"{total[key]} {label.lower()}" for key, label in paper_output.LABELS.items())
    scope = (f"{total['strict_arrival']} strict arrivals, {total['safety_refusal']} safety refusals, "
             f"{total['other_nonarrival']} bounded nonarrivals, {total['technical_censor']} technical censors "
             f"and {total['unexecuted']} unexecuted assignments")
    section = section.replace(previous_scope, scope, 1)
    revised = paper.replace(marker, section + marker)
    revised = revised.replace("Sections 6.8–6.15", "Sections 6.8–6.16", 1)
    if arms["rpp"]["classification"] == "strict_arrival" and arms["rp-ccr"]["classification"] == "other_nonarrival":
        boundary = "The task population and phase selection leave broader transfer and algorithm ranking unresolved."
        assert revised.count(boundary) == 1
        contrast = ("The refreshed-root pairs favored different methods on strict arrival. Full RP-CCR alone "
                    "arrived in the north comparison, while RPP arrived on the east map and RP-CCR missed the "
                    "heading limit. The task population and phase selection leave broader transfer and "
                    "algorithm ranking unresolved.")
        revised = revised.replace(boundary, contrast, 1)
    once, inputs = OUT / "QUEUE.once", OUT / "INPUTS.json"
    with once.open("x") as marker_file:
        marker_file.write(datetime.now(timezone.utc).isoformat() + "\n")
    record.save(inputs, record.transport.encoded(data))
    svg, owner, console = plot()
    assert PAPER.read_bytes() == original and not FIGURE.exists() and not INVENTORY.exists()
    record.save(FIGURE, svg.read_bytes())
    explanation = ("The original task uses a 0.34 m reference stop radius. The frozen physical classifier uses "
                   "a 0.45 m stopped-distance threshold and a 0.15 rad heading threshold. Figure 17 marks the "
                   "physical classification threshold. The original paper readout stopped before rendering "
                   "when it expected the two distance values to coincide.\n")
    record.save(INVENTORY, (paper_output.inventory(data, ARMS) + "\n" + explanation).encode())
    temporary = OUT / "MANUSCRIPT.next"
    record.save(temporary, revised.encode())
    temporary.replace(PAPER)
    result = OUT / "drive/RESULT.json"
    record.save(result, record.transport.encoded({"counts": total, "witness": witness, "new_vehicle_steps": 0,
                                                   "new_solver_queries": 0, "new_formal_assignments": 0}))
    files = [*sources, once, inputs, owner, console, PAPER, INVENTORY, FIGURE, FIGURE_SOURCE, classifier,
             *(HERE / leaf for leaf in ("PROTOCOL.md", "dispatch.py", "render.py"))]
    receipt = helper.publish(base, "readout", OUT, files)
    verify(base, indexer, token, receipt, [result, PAPER, INVENTORY, FIGURE])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
