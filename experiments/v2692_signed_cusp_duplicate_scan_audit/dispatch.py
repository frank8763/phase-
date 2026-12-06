"""Bind the physical cusp tape and archive the audit of its identical duplicate scan."""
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
PRIOR = RUNS / "v2691_signed_cusp_capture_entry"
KEY = "east_offset_approach_bar"
DRIVE = PRIOR / "rp-ccr/drive"
PRIOR_WAVE = "phase-v2691-signed-cusp-capture-entry"
WAVE = "phase-v2692-signed-cusp-duplicate-scan-audit"
ASSETS = ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz")
AUDITS = ("CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json", "RECONSTRUCTED_SIGNED_BLOCKS.jsonl")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    terminal = PRIOR / "QUEUE_EXIT"
    while not terminal.is_file():
        active = subprocess.run(["systemctl", "--user", "is-active", "--quiet", PRIOR_WAVE])
        if active.returncode and not terminal.is_file():
            raise RuntimeError("The original physical reference has no owned terminal state")
        time.sleep(2)
    assert terminal.read_text().strip() == "1"
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for line in (PRIOR / "OWNED_CHILD").read_text().splitlines():
        unit, pid, ticks, original_boot = line.split()
        stat = Path(f"/proc/{pid}/stat")
        if stat.is_file():
            assert original_boot != boot or stat.read_text().rsplit(")", 1)[1].split()[19] != ticks, unit

    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt(PRIOR_WAVE + "-physical")
    old_source = PRIOR / "SOURCE_READBACK.json"
    console = PRIOR / "rp-ccr-capture.console"
    originals = [old_source, console, *(DRIVE / name for name in ("FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                 "CAPABILITY_SUMMARY.json", "SIGNED_BLOCKS.jsonl", "NATIVE_REPLIES.jsonl"))]
    for path in originals:
        binder.bound_git(base, path, receipt)
    assert 'for packet in packets] == list(range(0, len(commands) + 1, 5))' in console.read_text()
    assert not (DRIVE / "RESULT.json").is_file()
    inherited = base.read(old_source)["files"]
    index = indexer.indexed_members(base, receipt, token)
    for path in (*originals, *(DRIVE / "vehicle" / name for name in ASSETS)):
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, index[name]) == index[name], name
    for name, sha in inherited.items():
        assert binder.digest(record, ROOT / name) == sha, name
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    sources = [*originals, receipt, terminal, once, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    remote = OUT / "SOURCE_READBACK.json"
    freeze(base, record, sources, "Freeze the duplicate-scan audit of the completed signed cusp continuation", remote, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        new_console = helper.invoke(base, "cusp", "audit", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    output = OUT / "drive"
    extras = [output / name for name in AUDITS if (output / name).is_file()]
    published = helper.publish(base, "readout", OUT, [*sources, remote, new_console, OUT / "OWNED_CHILD", *extras])
    result = output / "RESULT.json"
    if not result.is_file():
        binder.bound_git(base, output / "FAILURE.json", published)
        raise RuntimeError("The one saved-tape audit closed with a technical failure")
    for path in (result, *extras):
        binder.bound_git(base, path, published)
    assert base.read(result)["passed"] and len(extras) == len(AUDITS)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
