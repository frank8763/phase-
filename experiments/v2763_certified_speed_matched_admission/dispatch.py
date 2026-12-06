"""Bind the paired tapes, run one archival comparison and publish it."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2763-certified-speed-matched-admission"
PARENT = "v2762_certified_speed_paper_readout"
PARENT_WAVE = "phase-v2762-certified-speed-paper-readout"
PAPER = ROOT / "docs/paper_ras/working_20261126/SPEED_ADMISSION_EVIDENCE_20261207.md"
CTL = ["systemctl", "--user"]
DATA = ("DECISIONS.jsonl", "NATIVE_REPLIES.jsonl", "vehicle/INITIAL_STATE.npz", "vehicle/NATIVE_TRACE.npz",
        "vehicle/SENSORS.json.gz", "vehicle/CONTACTS.json.gz")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def write_report(data, parent_release):
    lines = ["# Matched admission after certified speed selection", "",
             "Each row describes archived full and axis-only RP-CCR tapes on the same layout and actor phase. "
             "Nominal and faster requests use the original 2,200-step brake, prediction floor and physical gates. "
             "A bound difference counts only at a shared recorded root and with the same native reply, causal observation, "
             "command, predicted poses and controls, static clearance and legality. The comparison excludes proposals "
             "examined by only one arm.", "",
             "| Layout and phase | Full / axis outcome | Common samples | Matched nominal / faster | Nominal / faster gate crossings |",
             "|---|---|---:|---:|---:|"]
    events = []
    for layout, phases in data["layouts"].items():
        for phase, row in phases.items():
            state = " / ".join(value.replace("_", " ") for value in row["classifications"])
            measurement = row["measurement"]
            if measurement is None:
                lines.append(f"| {layout}, {phase} | {state} | — | — | — |")
                continue
            proofs = [measurement["proofs"][kind] for kind in ("candidate", "speed_candidate")]
            matched = " / ".join(str(block["matched"]) for block in proofs)
            changes = " / ".join(str(len(block["admission_changes"])) for block in proofs)
            lines.append(f"| {layout}, {phase} | {state} | {measurement['exact_common_native']:,} | {matched} | {changes} |")
            for name, block in zip(("nominal", "faster"), proofs):
                for witness in block["admission_changes"]:
                    a, b = witness["actor_lower_m"]
                    selection = [event for event in witness["selected_motion"] if event is not None]
                    events.append(f"- At step {witness['native']:,} on {layout.lower()} {phase}, the shared "
                                  f"{witness['motion_native']:,}-step {name} request produced actor bounds of "
                                  f"{a:.6f} m and {b:.6f} m. The first differing realized control step was "
                                  f"{measurement['first_realized_control_difference_native'] or 'unobserved'}.")
                    if len(selection) == 2:
                        full, axis = selection
                        events.append(f"  The full arm selected {full['motion_native']:,} steps at "
                                      f"{full['request_speed_m_s']:.2f} m/s and the axis-only arm selected "
                                      f"{axis['motion_native']:,} steps at {axis['request_speed_m_s']:.2f} m/s.")
    lines.extend(("", *events, "", "The archived result also includes requests examined by each arm alone, "
                       "bound changes within the matched sets, and total proposer and certificate work. "
                       "The admission counts describe the matched requests in these development tapes.",
                  "", f"[Verified certified-speed comparison ledger]({parent_release})"))
    with PAPER.open("x") as stream:
        stream.write("\n".join(lines) + "\n")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    limit = time.monotonic() + 60300
    while subprocess.run([*CTL, "is-active", "--quiet", PARENT_WAVE]).returncode == 0:
        assert time.monotonic() < limit, "the paper readout did not release transport"
        time.sleep(8)
    upstream = RUNS / PARENT
    assert (upstream / "QUEUE_EXIT").read_text().strip() == "0" and (upstream / "QUEUE.once").is_file()

    sys.path.insert(0, str(EXP / PARENT))
    try:
        parent = load(EXP / PARENT / "dispatch.py")
    finally:
        sys.path.pop(0)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    parent_result = upstream / "drive/RESULT.json"
    prior = helper.receipt(PARENT_WAVE + "-readout")
    previous = binder.bound_git(base, parent_result, prior)
    prior_index = indexer.indexed_members(base, prior, token)
    name = str(parent_result.relative_to(ROOT))
    assert prior_index[name] == previous["git_readback"]["files"][name]

    ledgers = base.read(parent_result)["ledgers"]
    hashes, pairs, inputs = {}, {}, [prior, parent_result, upstream / "QUEUE_EXIT"]
    for layout, (_, _, folder, unit) in parent.LAYOUTS.items():
        pairs[layout] = {}
        arms = ledgers[layout]["adaptive"]
        for phase in parent.PHASES:
            labels = [f"{phase}-{arm}" for arm in parent.METHODS]
            statuses = [arms[label]["classification"] for label in labels]
            pair = {"classifications": statuses, "drives": []}
            pairs[layout][phase] = pair
            if any(status in ("technical_censor", "unexecuted") for status in statuses):
                continue
            for label in labels:
                drive = RUNS / folder / label / "drive"
                receipt = helper.receipt(f"{unit}-{label}")
                index = indexer.indexed_members(base, receipt, token)
                proof = binder.bound_git(base, drive / "RESULT.json", receipt)
                name = str((drive / "RESULT.json").relative_to(ROOT))
                assert index[name] == proof["git_readback"]["files"][name]
                assert proof["release_id"] == arms[label]["release_id"]
                for member in DATA:
                    path = drive / member
                    name = str(path.relative_to(ROOT))
                    digest = binder.digest(record, path)
                    assert digest == index[name], name
                    hashes[name] = digest
                pair["drives"].append(str(drive.relative_to(ROOT)))
                inputs.append(receipt)

    once, bound, owner = (OUT / name for name in ("QUEUE.once", "INPUTS.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    record.save(bound, record.transport.encoded({"sha256": hashes, "pairs": pairs}))
    compute = WAVE + "-compute"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", compute, "180s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "audit.py")], check=True)
    pid = subprocess.run([*CTL, "show", compute, "-p", "MainPID", "--value"], text=True, capture_output=True).stdout.strip()
    stat = Path(f"/proc/{pid}/stat")
    ownership = ""
    if pid.isdecimal() and stat.is_file():
        started = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        ownership = f"{compute} {pid} {started} {boot}\n"
    record.save(owner, ownership.encode())
    while subprocess.run([*CTL, "is-active", "--quiet", compute]).returncode == 0:
        time.sleep(2)
    console = OUT / "compute.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", compute, "--no-pager", "-o", "cat"], stdout=stream, check=True)
    report = OUT / "drive/RESULT.json"
    result = base.read(report)
    assert result["new_physical_steps"] == result["new_solver_calls"] == 0
    write_report(result, previous["release"])
    sources = [*inputs, once, bound, owner, console, report, PAPER,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "audit.py")),
               EXP / "v2735_dynamic_layout_transfer_readout/render.py", EXP / "v2751_supplemental_matched_bound_readout/screen.py"]

    def release_api(route, *, value=None):
        if route == f"{record.API}/releases" and value is not None:
            value["body"] = "Matched nominal and faster admission evidence from the six certified-speed development pairs."
        return base.transport_api(route, value=value)

    tag = WAVE + "-readout"
    with base.locks():
        record.sync(sources, "Archive matched admissions in the certified-speed development runs")
        record.transport.api = release_api
        try:
            record.archive(OUT, tag + "-20261206", extra=sources)
        finally:
            record.transport.api = base.transport_api
    receipt = helper.receipt(tag)
    index = indexer.indexed_members(base, receipt, token)
    for path in (report, PAPER):
        proved = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert index[name] == proved["git_readback"]["files"][name]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
