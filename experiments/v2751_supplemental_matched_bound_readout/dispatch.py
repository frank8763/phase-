"""Bind the verified traces and archive the same-input clearance readout."""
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
WAVE = "phase-v2751-supplemental-matched-bound-readout"
READOUT = RUNS / "v2749_supplemental_dynamic_transfer_readout"
PARENT_WAVE = "phase-v2749-supplemental-dynamic-transfer-readout"
PAPER_WAVE = "phase-v2750-supplemental-dynamic-paper-integration"
REPORT = ROOT / "docs/PHASE_SUPPLEMENTAL_MATCHED_BOUNDS_20261207.md"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


prior = load(EXP / READOUT.name / "dispatch.py", "phase_v2751_reporting_inputs")
PHASES, counts, contrasts = prior.PHASES, prior.counts, prior.contrasts


def report(result, url):
    lines = ["# Matched actor-clearance bounds in the supplemental layouts", "",
             "The audit compares only requests evaluated on the same measured state, causal observation, native proposal and predicted pose "
             "and control sequence. Requests evaluated by only one arm do not enter the matched counts. "
             "Higher and lower bounds are reported separately from admission changes and strict stopped arrivals.", "",
             "| Layout | Phase | Matched requests | Higher full bound | Higher axis bound | Equal bound | Different admission | Strict arrival difference |",
             "|---|---|---:|---:|---:|---:|---:|---:|"]
    for key, phases in result["layouts"].items():
        title = key.replace("_", " ").title()
        for phase, row in phases.items():
            if row is None:
                lines.append(f"| {title} | {phase.title()} | — | — | — | — | — | — |")
                continue
            lines.append(f"| {title} | {phase.title()} | {row['matched_candidates']} | {row['full_bound_higher']} | "
                         f"{row['axis_bound_higher']} | {row['actor_bound_equal']} | {len(row['different_admission'])} | "
                         f"{row['strict_arrival_difference']:+d} |")
    for key, phases in result["layouts"].items():
        for phase, row in phases.items():
            if row is None or not row["matched_candidates"]:
                continue
            title = key.replace("_", " ").title()
            low, high = row["minimum_full_minus_axis"], row["maximum_full_minus_axis"]
            lines.extend(["", f"{title} {phase} phase shares {row['exact_common_native']:,} native samples. "
                          f"Full minus axis-only actor clearance ranges from {low['full_minus_axis_m']:+.6f} m "
                          f"to {high['full_minus_axis_m']:+.6f} m among matched requests. "
                          f"The maximum occurs at step {high['native']:,} for a {high['motion_native']:,}-step request. "
                          f"The arms considered {row['full_only_candidate_keys']} and {row['axis_only_candidate_keys']} unilateral "
                          f"candidate keys and disagreed on the matched inputs for {row['same_key_input_differences']} shared keys."])
            for event in row["different_admission"]:
                full, axis = event["actor_lower_m"]
                lines.append(f"At step {event['native']:,}, the {event['motion_native']:,}-step shared request gave "
                             f"{full:.6f} m in full RP-CCR and {axis:.6f} m in the axis-only arm.")
    lines += ["", "The examined candidates depend on the recorded decisions and the original stopping rules. The counts "
              "describe the reviewed tapes. They do not estimate an admission probability over new inputs.", "",
              f"[Verified supplemental comparison ledger]({url})"]
    with REPORT.open("x") as stream:
        stream.write("\n".join(lines) + "\n")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user"]
    limit = time.monotonic() + 127400
    while any(subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0 for unit in (PARENT_WAVE, PAPER_WAVE)):
        assert time.monotonic() < limit
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(READOUT)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt(PARENT_WAVE + "-readout")
    index = indexer.indexed_members(base, receipt, token)
    prior_inputs, prior_result = READOUT / "INPUTS.json", READOUT / "drive/RESULT.json"
    for path in (prior_inputs, prior_result):
        source = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert source["git_readback"]["files"][name] == index[name]
    traces, data = base.read(prior_inputs), base.read(prior_result)
    assert traces["arms"] == data["arms"]
    assert set(traces["drives"]) == set(data["paired"]) == set(PHASES)
    once, inputs, owner = (OUT / name for name in ("QUEUE.once", "INPUTS.json", "OWNED_CHILD"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    record.save(inputs, record.transport.encoded({
        "sha256": traces["sha256"], "drives": traces["drives"], "paired": data["paired"],
    }))
    unit = WAVE + "-compute"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "screen.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    process = Path(f"/proc/{pid}/stat")
    with owner.open("x") as stream:
        if pid.isdecimal() and process.is_file():
            ticks = process.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            stream.write(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "compute.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    result = OUT / "drive/RESULT.json"
    readout = base.read(result)
    assert readout["new_physical_steps"] == readout["new_solver_calls"] == 0
    report(readout, base.read(receipt)["release"])
    verified = helper.publish(base, "readout", OUT, [
        receipt, prior_inputs, prior_result, once, inputs, owner, console, REPORT,
        *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "screen.py")),
        EXP / "v2735_dynamic_layout_transfer_readout/render.py",
    ])
    for path in (result, REPORT):
        binder.bound_git(base, path, verified)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
