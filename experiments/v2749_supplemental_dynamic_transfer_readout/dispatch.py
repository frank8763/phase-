"""Verify the three prospective ledgers and publish their paired readout."""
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
WAVE = "phase-v2749-supplemental-dynamic-transfer-readout"
REPORT = ROOT / "docs/PHASE_SUPPLEMENTAL_DYNAMIC_TRANSFER_20261207.md"
FIGURE = OUT / "drive/SUPPLEMENTAL_DYNAMIC_TRANSFER.svg"
LAYOUTS = {
    "south": ("v2746_south_dynamic_paired_transfer", "phase-v2746-south-dynamic-paired-transfer"),
    "west": ("v2747_west_dynamic_paired_transfer", "phase-v2747-west-dynamic-paired-transfer"),
    "north_offset": ("v2748_north_offset_dynamic_paired_transfer", "phase-v2748-north-offset-dynamic-paired-transfer"),
}
PHASES = dict.fromkeys(LAYOUTS, ("positive", "negative"))


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prior = load(EXP / "v2735_dynamic_layout_transfer_readout/dispatch.py", "phase_v2749_original_counts")
METHODS, STATUS, VALID = prior.METHODS, prior.STATUS, prior.VALID
counts, contrasts = prior.counts, prior.contrasts


def write_report(result, receipts, prior_result):
    arms = result["arms"]
    lines = [
        "# Supplemental dynamic transfer", "",
        "The south, west and north offset layouts each have two registered actor phases. The four methods and the "
        "RP-CCR axis-only arm use the same measured stationary prefix, public map, signed route, motion domain and "
        "complete 2,200-step brake within each phase. Full and axis-only RP-CCR share the original proposer and work caps.",
        "", "| Layout | Assigned | Strict arrivals | Safety refusals | Bounded nonarrivals | Technical censors | Unexecuted |",
        "|---|---:|---:|---:|---:|---:|---:|",
    ]
    for layout, values in result["counts"].items():
        name = layout.replace("_", " ").title()
        lines.append(f"| {name} | {len(arms[layout])} | " + " | ".join(str(values[key]) for key in STATUS) + " |")
    lines += ["", "The earlier north and east comparison remains a separate development record. "
              f"It reported {prior_result['counts']['north']['strict_arrival']} strict north arrival and "
              f"{prior_result['counts']['east']['strict_arrival']} strict east arrivals in ten slots per layout. "
              "[Earlier two-layout comparison](PHASE_DYNAMIC_LAYOUT_TRANSFER_20261207.md)", "",
              "The figure shows terminal goal distance. Its 0.45 m marker is the distance component of strict stopped arrival. "
              "The original heading, speed, replay and physical gates also apply.", ""]
    for layout, phases in PHASES.items():
        title = layout.replace("_", " ").title()
        lines += [f"## {title}", "",
                  "| Phase | Method | Outcome | New motion steps | Native calls | Terminal distance (m) |",
                  "|---|---|---|---:|---:|---:|"]
        for phase in phases:
            for method in METHODS:
                row = arms[layout][f"{phase}-{method}"]
                event = row["classification"]
                values = (f"{row['movement_native']} | {row['solver_calls']} | {row['terminal_distance_m']:.3f}"
                          if event in VALID else "— | — | —")
                lines.append(f"| {phase.title()} | {method.upper()} | {STATUS[event]} | {values} |")
        lines += ["", "| Phase | Baseline | Full RP-CCR arrival difference | Full RP-CCR distance reduction (m) |",
                  "|---|---|---:|---:|"]
        for phase in phases:
            for method, row in result["baseline_contrasts"][layout][phase].items():
                values = f"{row['arrival_difference']:+d} | {row['terminal_distance_reduction_m']:+.3f}" if row["available"] else "— | —"
                lines.append(f"| {phase.title()} | {method.upper()} | {values} |")
        for phase in phases:
            difference = result["ablation_mechanisms"][layout][phase]
            if difference is None:
                lines += ["", f"The {phase} phase lacks an auditable ablation pair."]
                continue
            first = difference["first_realized_control_difference_native"]
            common = difference["exact_common_native"]
            calls, expansions = difference["proposal_calls"], difference["expansions"]
            departure = f"The first differing control was at step {first:,}." if first else "Controls agreed over the common tape."
            lines += ["", f"The {phase} phase shares {common:,} exact native samples. {departure} "
                      f"Full and axis-only made {calls[0]} and {calls[1]} calls and expanded {expansions[0]} and {expansions[1]} nodes."]
            witness = difference["matched_admission_witness"]
            if witness:
                a, b = witness["actor_lower_m"]
                decisions = ["admitted" if flag else "refused" for flag in witness["admitted"]]
                lines.append(f"At step {witness['native']:,}, the same {witness['candidate_motion_native']:,}-step request "
                             f"was {decisions[0]} by full history at {a:.6f} m and {decisions[1]} by the axis-only arm at {b:.6f} m.")
        lines += ["", f"[Verified {title.lower()} ledger]({receipts[layout]})", ""]
    lines += ["A positive arrival difference favors full RP-CCR in the measured phase. A positive distance reduction "
              "puts full RP-CCR closer to the goal at termination. Each pair of phases belongs to one layout. "
              "These comparisons report the registered configurations in the measured layouts."]
    with REPORT.open("x") as stream:
        stream.write("\n".join(lines) + "\n")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user"]
    deadline = time.monotonic() + 121500
    while any(subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0 for _, unit in LAYOUTS.values()):
        assert time.monotonic() < deadline
        time.sleep(8)
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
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

    prior_result = RUNS / "v2735_dynamic_layout_transfer_readout/drive/RESULT.json"
    prior_receipt = helper.receipt("phase-v2735-dynamic-layout-transfer-readout-readout")
    verify(prior_result, prior_receipt, indexer.indexed_members(base, prior_receipt, token))
    sources = [prior_result, prior_receipt, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "render.py")),
               EXP / "v2735_dynamic_layout_transfer_readout/render.py", EXP / "v2735_dynamic_layout_transfer_readout/dispatch.py"]
    arms, hashes, drives, urls = {}, {}, {}, {}
    for key, (folder, unit) in LAYOUTS.items():
        scope = RUNS / folder
        close(scope)
        ledger = scope / "SUMMARY/drive/RESULT.json"
        receipt = helper.receipt(unit + "-summary")
        urls[key] = verify(ledger, receipt, indexer.indexed_members(base, receipt, token))["release"]
        value = base.read(ledger)
        assert value["motion_block_cap"] == 2100 and value["anchor"] == "natural_reset_2200"
        registered = base.read(scope / "ASSIGNMENTS.json")["arms"]
        arms[key], drives[key] = value["arms"], {}
        assert set(arms[key]) == set(registered) == {f"{phase}-{method}" for phase in PHASES[key] for method in METHODS}
        sources.extend((ledger, receipt, scope / "ASSIGNMENTS.json", scope / "QUEUE_EXIT", scope / "OWNED_CHILD"))
        for label, row in arms[key].items():
            event = row["classification"]
            assert event in STATUS and [row["phase"], row["method"]] == registered[label]
            drive = scope / label / "drive"
            if event == "unexecuted":
                assert not drive.exists()
                continue
            receipt = helper.receipt(f"{unit}-{label}")
            index = indexer.indexed_members(base, receipt, token)
            sources.append(receipt)
            terminal = drive / "RESULT.json"
            if not terminal.is_file():
                assert event == "technical_censor"
                verify(drive / "FAILURE.json", receipt, index)
                continue
            proof = verify(terminal, receipt, index)
            assert row == {**base.read(terminal), "release_id": proof["release_id"]}
            assert row["stop_native"] == 2200 and row["matched_prefix_native"] == 2200
            for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json"):
                path = drive / name
                verify(path, receipt, index)
                assert base.read(path)["passed"]
            if event in VALID and label.endswith(("rp-ccr", "rp-ccr-axis")):
                drives[key][label] = str(drive.relative_to(ROOT))
                for path in (*(drive / name for name in ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl")),
                             *(drive / "vehicle" / name for name in ("INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz", "CONTACTS.json.gz"))):
                    name = str(path.relative_to(ROOT))
                    assert binder.digest(record, path) == index[name]
                    hashes[name] = index[name]

    once, inputs, owner = (OUT / name for name in ("QUEUE.once", "INPUTS.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    record.save(inputs, record.transport.encoded({"sha256": hashes, "drives": drives, "arms": arms}))
    unit = WAVE + "-figure"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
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
    assert FIGURE.is_file() and data["arms"] == arms and data["counts"] == {key: counts(rows) for key, rows in arms.items()}
    write_report(data, urls, base.read(prior_result))
    receipt = helper.publish(base, "readout", OUT, [*sources, once, inputs, owner, console, FIGURE, REPORT])
    for path in (result, FIGURE, REPORT):
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
