"""Bind and archive the paired 2,100-step ablation figure."""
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
ORIGINAL = RUNS / "v2719_north_mid_commitment"
ORIGINAL_WAVE = "phase-v2719-north-mid-commitment"
PARENT = RUNS / "v2722_north_mid_transport_resume"
READOUT = RUNS / "v2723_north_commitment_continuation_paper"
PARENT_WAVE = "phase-v2722-north-mid-transport-resume"
READOUT_WAVE = "phase-v2723-north-commitment-continuation-paper"
WAVE = "phase-v2724-north-mid-restored-figure"
PAPER = ROOT / "docs/paper_ras/working_20261126/MANUSCRIPT.md"
REPORT = ROOT / "docs/PHASE_NORTH_COMMITMENT_SENSITIVITY_20261207.md"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    ctl = ["systemctl", "--user"]
    while any(subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0
              for unit in (PARENT_WAVE, READOUT_WAVE)):
        time.sleep(10)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    binder = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = helper.load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    closed = helper.load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    closed(PARENT)
    assert (READOUT / "QUEUE_EXIT").read_text().strip() == "0"

    record = base.record
    original_api = base.transport_api

    def retry_blob_read(route, *, value=None):
        for attempt in range(3):
            try:
                return original_api(route, value=value)
            except subprocess.TimeoutExpired:
                if value is not None or "/git/blobs/" not in route or attempt == 2:
                    raise
                time.sleep(2 * (attempt + 1))

    base.transport_api = record.transport.api = retry_blob_read
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    sources = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "render.py")]
    summary = PARENT / "SUMMARY/drive/RESULT.json"
    summary_receipt = helper.receipt(PARENT_WAVE + "-summary")
    binder.bound_git(base, summary, summary_receipt)
    readout = READOUT / "drive/RESULT.json"
    report_receipt = helper.receipt(READOUT_WAVE + "-readout")
    for path in (readout, REPORT):
        binder.bound_git(base, path, report_receipt)
    sources.extend((summary, summary_receipt, readout, REPORT, report_receipt))
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    inputs = {"sha256": {}, "drives": []}
    for label in ("east-rp-ccr", "east-rp-ccr-axis", "west-rp-ccr", "west-rp-ccr-axis"):
        drive = ORIGINAL / label / "drive"
        receipt = helper.receipt(f"{ORIGINAL_WAVE}-{label}")
        index = indexer.indexed_members(base, receipt, token)
        inputs["drives"].append(str(drive.relative_to(ROOT)))
        sources.append(receipt)
        reports = [drive / name for name in ("RESULT.json", "TRAJECTORY_AUDIT.json", "REPLAY.json",
                                            "INDEPENDENT_AUDIT.json", "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl")]
        for path in reports:
            binder.bound_git(base, path, receipt)
        expected = "strict_arrival" if label == "east-rp-ccr" else "safety_refusal"
        assert base.read(reports[0])["classification"] == expected
        assert all(base.read(path)["passed"] for path in reports[1:4])
        sources.extend(reports)
        for path in (*reports, *(drive / "vehicle" / name for name in ("NATIVE_TRACE.npz", "SENSORS.json.gz",
                                                                     "CONTACTS.json.gz"))):
            relative = str(path.relative_to(ROOT))
            inputs["sha256"][relative] = index[relative]
            assert binder.digest(record, path) == index[relative], relative

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    input_path = OUT / "INPUTS.json"
    record.save(input_path, record.transport.encoded(inputs))
    unit = WAVE + "-figure"
    subprocess.run([str(EXP / "phase_cpu_partition/launch.sh"), "4", unit, "120s",
                    "/home/linghu/miniconda3/envs/mk_mujoco/bin/python", "-B", str(HERE / "render.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    process = Path(f"/proc/{pid}/stat")
    owner = OUT / "OWNED_CHILD"
    if pid.isdecimal() and process.is_file():
        ticks = process.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        owner.write_text(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit]).returncode == 0:
        time.sleep(2)
    console = OUT / "render.console"
    console.write_bytes(subprocess.check_output(["journalctl", "--user", "-u", unit, "-o", "cat", "--no-pager"]))
    result = OUT / "drive/RESULT.json"
    figure = OUT / "drive/NORTH_MID_ABLATION.svg"
    assert base.read(result)["same_east_proposal_and_west_trace"] and figure.is_file()
    text = PAPER.read_text()
    marker = "## 7. Discussion"
    assert text.count(marker) == 1 and REPORT.name in text
    assert "NORTH_MID_ABLATION.svg" not in text
    figure_section = (
        "![Intermediate-cap paired history ablation](../../../runs/v2724_north_mid_restored_figure/drive/NORTH_MID_ABLATION.svg)\n\n"
        "**Figure 10.** At the matched east state, periodic history admits the shared 400-step proposal "
        "followed by the full brake. The terminal-distance panel shows both phase-specific pairs. "
        "A strict arrival additionally requires the heading, stopped-speed and audit checks.\n\n"
    )
    PAPER.write_text(text.replace(marker, figure_section + marker))
    receipt = helper.publish(base, "readout", OUT, [*sources, input_path, once, console, figure, PAPER,
                            *([owner] if owner.is_file() else [])])
    for path in (result, figure, PAPER):
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
