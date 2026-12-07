"""Wait for the registered queue, render the paper results and read back the archive."""
from datetime import datetime, timedelta, timezone
import os
from pathlib import Path
from importlib.util import module_from_spec, spec_from_file_location
import subprocess
import sys
import time

import bind
from readout import CONTINUED, EXP, HERE, ORIGINAL, OUT, ROOT, read


WAVE = "phase-v2827-staggered-dynamic-readout"
PARENT = "phase-v2826-staggered-dynamic-unused-slots.service"


def run_paper():
    unit = WAVE + "-paper"
    launcher = EXP / "phase_cpu_partition/launch.sh"
    processor = HERE / "readout.py"
    updater = HERE / "paper.py"
    command = ["bash", "-ec", '"$1" -B "$2" && "$1" -B "$3"', "_", sys.executable, str(processor), str(updater)]
    subprocess.run([str(launcher), "6", unit, "180s", *command], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()

    stat = Path("/proc") / pid / "stat"
    with (OUT / "OWNED_CHILD").open("x") as owner:
        if pid.isdecimal() and pid != "0" and stat.is_file():
            ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            owner.write(f"{unit} {pid} {ticks} {boot}\n")
    limit = time.monotonic() + 186
    while subprocess.run([*ctl, "is-active", "--quiet", unit], timeout=5).returncode == 0:
        assert time.monotonic() < limit, unit
        time.sleep(2)
    with (OUT / "PAPER.console").open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"],
                       stdout=stream, check=True, timeout=15)


def main():
    assert os.sched_getaffinity(0) == {5}
    end = datetime.fromisoformat(read(ORIGINAL / "PRECLAIM_FAILURE_01/RESULT.json")["cutoff"])
    while subprocess.run(["systemctl", "--user", "is-active", "--quiet", PARENT], timeout=5).returncode == 0:
        assert datetime.now(timezone.utc) < end + timedelta(minutes=5)
        time.sleep(12)
    assert (CONTINUED / "QUEUE_EXIT").read_text().strip() == "0"
    bind.main()

    marker = OUT / "QUEUE.once"
    with marker.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    run_paper()


    spec = spec_from_file_location("phase_v2827_publish", EXP / "v2323_global_static_pair/dispatch.py")
    base = module_from_spec(spec)
    spec.loader.exec_module(base)
    record = base.record
    base.record.transport.api = base.transport_api
    paper = ROOT / "docs/paper_ras/working_20261126"
    products = [paper / name for name in ("MANUSCRIPT.md", "NORTH_STAGGERED_REFERENCE_REPRODUCIBILITY_20261207.md",
                                           "figures/north_staggered_dynamic.svg")]
    drive = OUT / "drive"
    assert products[2].read_bytes() == (drive / "NORTH_STAGGERED_DYNAMIC.svg").read_bytes()
    assert "#### Four-method dynamic comparison and RP-CCR forecast ablation" in products[0].read_text()
    assert "## Four-method dynamic comparison and matched RP-CCR ablation" in products[1].read_text()
    upstream = [EXP / "v2735_dynamic_layout_transfer_readout" / name for name in ("render.py", "dispatch.py")]
    upstream.append(EXP / "v2751_supplemental_matched_bound_readout/screen.py")
    paths = [drive / "RESULT.json", marker, OUT / "INPUT_READBACK.json", OUT / "OWNED_CHILD",
             *products, *upstream, *sorted(HERE.glob("*.py")), HERE / "PROTOCOL.md"]

    tag = WAVE + "-20261206"
    with base.locks():
        record.sync(paths, "Report the verified north staggered four-method and ablation outcomes")
        record.archive(OUT, tag, extra=paths)
    receipt = read(ROOT / "runs" / (tag + "-transport") / "REMOTE_CLOSURE.json")
    assert receipt["verified_members"] and receipt["verified_blocks"]
    for path in [drive / "RESULT.json", *products]:
        assert receipt["git_readback"]["files"][str(path.relative_to(ROOT))] == record.transport.sha(path.read_bytes())


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        OUT.mkdir(exist_ok=True)
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
