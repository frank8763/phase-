"""Bind the complete two-layout outcomes and publish an evidence-limited readout."""
from collections import Counter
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
EAST = RUNS / "v2734_east_dynamic_paired_transfer"
EAST_WAVE = "phase-v2734-east-dynamic-paired-transfer"
NORTH = RUNS / "v2723_north_commitment_continuation_paper"
NORTH_WAVE = "phase-v2723-north-commitment-continuation-paper"
WAVE = "phase-v2735-dynamic-layout-transfer-readout"
PAPER = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
REPORT = ROOT / "docs/PHASE_DYNAMIC_LAYOUT_TRANSFER_20261207.md"
FIGURE = OUT / "drive/DYNAMIC_LAYOUT_TRANSFER.svg"
METHODS = ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
PHASES = {"north": ("east", "west"), "east": ("positive", "negative")}
STATUS = {"strict_arrival": "Strict arrival", "safety_refusal": "Safety refusal", "other_nonarrival": "Bounded nonarrival",
          "technical_censor": "Technical censor", "unexecuted": "Unexecuted"}
VALID = {"strict_arrival", "safety_refusal", "other_nonarrival"}


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def counts(arms):
    totals = Counter(row["classification"] for row in arms.values())
    return {key: totals[key] for key in STATUS}


def contrasts(arms, phases):
    results = {}
    for phase in phases:
        full, axis, *baseline = [arms[f"{phase}-{method}"] for method in METHODS]
        valid = full["classification"] in VALID and all(row["classification"] in VALID for row in baseline)
        paired = full["classification"] in VALID and axis["classification"] in VALID
        full_arrived = full["classification"] == "strict_arrival"
        successes = sum(row["classification"] == "strict_arrival" for row in baseline)
        results[phase] = {"four_methods_available": valid, "full_arrived": full_arrived, "baseline_arrivals": successes,
                          "full_only_arrival": valid and full_arrived and successes == 0,
                          "ablation_available": paired,
                          "arrival_difference": int(full_arrived) - int(axis["classification"] == "strict_arrival") if paired else None,
                          "terminal_distance_reduction_m": axis["terminal_distance_m"] - full["terminal_distance_m"] if paired else None}
    return results


def write_report(data, urls):
    arms, paired = data["arms"], data["paired"]
    lines = ["# Transfer of the 2,100-step dynamic comparison", "",
             "The original shifted north opening and the new east opening are separate layouts. Each layout has two obstacle phases. "
             "All methods within a phase used the same measured stationary prefix, route, public geometry and shared motion limits. "
             "Native query policies and realized workloads are disclosed per arm.", "",
             "The east layout passed both prespecified geometry phase checks. The other three new layouts each lacked one phase witness "
             "and remain outside the dynamic comparison. The first four east executions were grouped by phase as full RP-CCR and its ablation. "
             "The written protocol ordered them by method. The archived slot assignments retain the actual execution order.", "",
             "| Layout | Assigned | Strict arrival | Safety refusal | Bounded nonarrival | Technical censor | Unexecuted |",
             "|---|---:|---:|---:|---:|---:|---:|"]
    for scope in PHASES:
        lines.append(f"| {scope.title()} | 10 | " + " | ".join(str(data["counts"][scope][key]) for key in STATUS) + " |")
    for scope, phases in PHASES.items():
        lines.extend(("", f"## {scope.title()} layout", "",
                      "| Phase | Method | Outcome | New motion steps | Solver calls | Stopped distance (m) |",
                      "|---|---|---|---:|---:|---:|"))
        for phase in phases:
            for method in METHODS:
                row = arms[scope][f"{phase}-{method}"]
                event = row["classification"]
                endpoints = (f"{row['movement_native']} | {row['solver_calls']} | {row['terminal_distance_m']:.3f}"
                             if event in VALID else "— | — | —")
                lines.append(f"| {phase.title()} | {method.upper()} | {STATUS[event]} | {endpoints} |")
        lines.append("")
        for phase, contrast in paired[scope].items():
            if contrast["ablation_available"]:
                lines.extend((f"{phase.title()} phase terminal distance reduction for full RP-CCR relative to its axis-only arm "
                              f"was {contrast['terminal_distance_reduction_m']:+.3f} m. The strict-arrival difference was "
                              f"{contrast['arrival_difference']:+d}.", ""))
        lines.append(f"[Verified {scope} outcome ledger]({urls[scope]})")
    lines.extend(("", "## East matched-history evidence", ""))
    for phase, row in data["east_mechanism"].items():
        if row is None:
            lines.extend((f"The {phase} phase lacks a complete auditable history pair.", ""))
            continue
        first = row["first_realized_control_difference_native"]
        lines.extend((f"The {phase} phase shared {row['exact_common_native']:,} full-state samples. "
                      + (f"The first differing actuator command was at step {first:,}. " if first is not None else
                         "No actuator divergence occurred within the common observation interval. ")
                      + f"Full and axis-only used {row['proposal_calls'][0]} and {row['proposal_calls'][1]} native calls and "
                      f"{row['expansions'][0]} and {row['expansions'][1]} expansions.", ""))
        witness = row["matched_admission_witness"]
        if witness:
            lo, hi = witness["actor_lower_m"]
            decisions = ["admitted" if passed else "refused" for passed in witness["admitted"]]
            lines.extend((f"At step {witness['native']:,}, the same {witness['candidate_motion_native']:,}-step proposal carried "
                          f"identical predicted poses and controls. Full history {decisions[0]} it at {lo:.3f} m, and the "
                          f"axis-only arm {decisions[1]} it at {hi:.3f} m.", ""))
        else:
            lines.extend(("The retained matched decisions did not verify a differing admission for one identical candidate.", ""))
    lines.append("The results describe the registered configurations in these two layouts. Overall superiority remains unresolved.")
    with REPORT.open("x") as stream:
        stream.write("\n".join(lines) + "\n")


def update_paper(data):
    east = data["counts"]["east"]
    contrasts_text = []
    for phase, row in data["paired"]["east"].items():
        if row["four_methods_available"]:
            full = "reached the strict goal" if row["full_arrived"] else "stopped short of the strict goal"
            contrasts_text.append(f"In the {phase} phase, full RP-CCR {full}. The three baselines produced {row['baseline_arrivals']} strict arrivals.")
        if row["ablation_available"]:
            contrasts_text.append(f"In that phase, the full-versus-axis distance reduction was {row['terminal_distance_reduction_m']:+.3f} m "
                                  f"and the strict-arrival difference was {row['arrival_difference']:+d}.")
    paragraph = (
        "### 6.9 Transfer to an independent east layout\n\n"
        "The east layout uses a vertical actor in a different opening geometry. Both phases met the preregistered geometry and "
        "stationary gates. Three other prospective layouts lacked one phase witness each. "
        f"The ten east slots yielded {east['strict_arrival']} strict arrivals, {east['safety_refusal']} safety refusals, "
        f"{east['other_nonarrival']} bounded nonarrivals, {east['technical_censor']} technical censors and {east['unexecuted']} unexecuted slots. "
        "All assigned slots remain in the denominator. The full and axis-only comparisons share the same native proposer and ceilings. "
        "Each phase contributes a within-layout comparison. " + " ".join(contrasts_text)
        + " [Two-layout results and archive ledger](../../PHASE_DYNAMIC_LAYOUT_TRANSFER_20261207.md)\n\n"
    )
    figure = ("![Stopped goal distances in the independent dynamic layouts]"
              "(../../../runs/v2735_dynamic_layout_transfer_readout/drive/DYNAMIC_LAYOUT_TRANSFER.svg)\n\n"
              "**Figure 11.** Circles indicate strict stopped arrivals, squares indicate safety refusals and diamonds indicate bounded nonarrivals. "
              "The dashed line is the positional component of the strict arrival gate.\n\n")
    text = PAPER.read_text()
    marker = "## 7. Discussion"
    assert text.count(marker) == 1 and REPORT.name not in text
    PAPER.write_text(text.replace(marker, paragraph + figure + marker))


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user"]
    while not (EAST / "QUEUE_EXIT").is_file():
        if subprocess.run([*ctl, "is-active", "--quiet", EAST_WAVE]).returncode:
            assert (EAST / "QUEUE_EXIT").is_file(), "East transfer lacks an owned terminal ledger"
            break
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(EAST)
    assert (NORTH / "QUEUE_EXIT").read_text().strip() == "0"
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    def verify(path, receipt, index):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
        return proof

    east, north = EAST / "SUMMARY/drive/RESULT.json", NORTH / "drive/RESULT.json"
    east_receipt, north_receipt = helper.receipt(EAST_WAVE + "-summary"), helper.receipt(NORTH_WAVE + "-readout")
    urls = {}
    for key, path, receipt in (("east", east, east_receipt), ("north", north, north_receipt)):
        urls[key] = verify(path, receipt, indexer.indexed_members(base, receipt, token))["release"]
    assert base.read(east)["motion_block_cap"] == 2100 and base.read(east)["anchor"] == "natural_reset_2200"
    assert base.read(north)["cohorts"][-1][1] == 2100
    arms = {key: base.read(path)["arms"] for key, path in (("east", east), ("north", north))}
    for key, phases in PHASES.items():
        assert set(arms[key]) == {f"{phase}-{method}" for phase in phases for method in METHODS}
    sources = [east, north, east_receipt, north_receipt, EAST / "ASSIGNMENTS.json", EAST / "QUEUE_EXIT", EAST / "OWNED_CHILD",
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "render.py"))]
    hashes, drives = {}, {}
    for label, row in arms["east"].items():
        if row["classification"] == "unexecuted":
            continue
        drive = EAST / label / "drive"
        receipt = helper.receipt(f"{EAST_WAVE}-{label}")
        index = indexer.indexed_members(base, receipt, token)
        sources.append(receipt)
        result = drive / "RESULT.json"
        if not result.is_file():
            assert row["classification"] == "technical_censor"
            verify(drive / "FAILURE.json", receipt, index)
            continue
        proof = verify(result, receipt, index)
        assert row == {**base.read(result), "release_id": proof["release_id"]}
        for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
            path = drive / name
            verify(path, receipt, index)
            assert base.read(path)["passed"]
        if label.endswith(("rp-ccr", "rp-ccr-axis")) and row["classification"] in VALID:
            drives[label] = str(drive.relative_to(ROOT))
            for path in (*(drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl")),
                         *(drive / "vehicle" / name for name in ("INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz"))):
                name = str(path.relative_to(ROOT))
                assert binder.digest(record, path) == index[name]
                hashes[name] = index[name]

    once, inputs, owner = (OUT / name for name in ("QUEUE.once", "INPUTS.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    record.save(inputs, record.transport.encoded({"sha256": hashes, "east_drives": drives, "arms": arms}))
    unit = WAVE + "-figure"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "120s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "render.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    process = Path(f"/proc/{pid}/stat")
    with owner.open("x") as stream:
        if pid.isdecimal() and process.is_file():
            ticks = process.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            stream.write(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "render.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    result = OUT / "drive/RESULT.json"
    data = base.read(result)
    assert FIGURE.is_file() and data["arms"] == arms
    assert data["counts"] == {key: counts(rows) for key, rows in arms.items()}
    write_report(data, urls)
    update_paper(data)
    receipt = helper.publish(base, "readout", OUT, [*sources, once, inputs, owner, console, FIGURE, REPORT, PAPER])
    for path in (result, FIGURE, REPORT, PAPER):
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
