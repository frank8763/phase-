"""Verify the result ledgers, produce the paper readout and seal its archive."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import sys
import time

from readout import INVENTORY, OUT, PAPER, ROOT, RUNS, SCOPES, SCREEN, SCREEN_TAG, read, receipt


HERE = Path(__file__).resolve().parent
EXP = ROOT / "experiments"
WAVE = "phase-v2830-dynamic-comparison-paper"
SCREEN_SCOPE = SCREEN.parents[1]
SCREEN_SERVICES = ("phase-v2829-staggered-static-terminal-screen.service",
                   "phase-v2829-staggered-static-terminal-screen-recovery.service")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base.record.transport.api = base.transport_api
    load(EXP / "v2829_staggered_static_terminal_screen/dispatch.py").small_asset_readback(base.record)
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(base.record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = base.record.transport.run([str(base.record.transport.GH), "auth", "token"]).stdout.decode().strip()
    files = {}
    inputs = []
    for scope, tag, _ in SCOPES.values():
        proof = receipt(tag)
        files.update(verify(base, indexer, token, proof, [RUNS / scope / "RESULT.json"]))
        inputs.append(proof)

    ctl = ["systemctl", "--user"]
    limit = time.monotonic() + 1250
    while any(subprocess.run([*ctl, "is-active", "--quiet", unit], timeout=5).returncode == 0
              for unit in SCREEN_SERVICES):
        assert time.monotonic() < limit
        time.sleep(6)
    if (SCREEN_SCOPE / "QUEUE_EXIT").read_text().strip() == "0":
        closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
        closed(SCREEN_SCOPE)
        proof = receipt(SCREEN_TAG)
        files.update(verify(base, indexer, token, proof, [SCREEN]))
        inputs.append(proof)

    once, table, owner = (OUT / name for name in ("QUEUE.once", "INPUT_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    base.record.save(table, base.record.transport.encoded({
        "files": files, "verified_static_screen": str(SCREEN.relative_to(ROOT)) in files,
    }))
    unit = WAVE + "-readout"
    launcher = EXP / "phase_cpu_partition/launch.sh"
    subprocess.run([str(launcher), "6", unit, "120s", sys.executable, "-B", str(HERE / "readout.py")], check=True)
    pid = subprocess.check_output([*ctl, "show", unit, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path("/proc") / pid / "stat"
    with owner.open("x") as stream:
        if pid.isdecimal() and pid != "0" and stat.is_file():
            ticks = stat.read_text().rsplit(")", 1)[1].split()[19]
            boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            stream.write(f"{unit} {pid} {ticks} {boot}\n")
    while subprocess.run([*ctl, "is-active", "--quiet", unit], timeout=5).returncode == 0:
        time.sleep(2)
    console = OUT / "READOUT.console"
    with console.open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", unit, "--no-pager", "-o", "cat"],
                       stdout=stream, timeout=15, check=True)
    result = OUT / "drive/RESULT.json"
    assert result.is_file() and "### 6.18 " in PAPER.read_text()
    proof = helper.publish(base, "paper", OUT, [once, owner, console, table, PAPER, INVENTORY, *inputs,
                           *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "readout.py"))])
    verify(base, indexer, token, proof, [result, PAPER, INVENTORY])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
