"""Verify all recorded south files and bind the unused west work once."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PREVIOUS = RUNS / "v2771_south_west_source_binding_recovery"
PREVIOUS_WAVE = "phase-v2771-south-west-source-binding-recovery"
WAVE = "phase-v2772-south-readout-west-screen"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


SCOPES = load(EXP / PREVIOUS.name / "dispatch.py").SCOPES


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PREVIOUS_WAVE]).returncode != 0
    assert (PREVIOUS / "QUEUE_EXIT").read_text().strip() == "1" and (PREVIOUS / "QUEUE.once").is_file()
    assert not (PREVIOUS / "west_negative").exists()
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt(PREVIOUS_WAVE + "-readout")
    index = indexer.indexed_members(base, receipt, token)
    source = PREVIOUS / "SOURCE_READBACK.json"
    failed = PREVIOUS / "drive/FAILURE.json"
    assert base.read(failed)["error"] == "KeyError: 'rpccr_planner'"
    original = PREVIOUS / "south_positive/positive-rp-ccr"
    replies = [original / method / name for method in ("rp-ccr", "rp-ccr-axis", "rpp", "dwa", "mppi")
               for name in ("PROPOSALS.json", "CANDIDATES.jsonl")]
    inherited = dict(base.read(source)["files"])
    for path in (source, failed, *replies):
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, index[name]) == index[name] == proof["git_readback"]["files"][name]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name
    assert not any((OUT / part).exists() for part in ("QUEUE.once", "drive", "west_negative"))
    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    owner.touch(exist_ok=False)
    sources = [receipt, source, failed, once, *replies, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind all archived south replies and the unused west screen", frozen, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 1200)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    extras = sorted(OUT.glob("*/*/*/PROPOSALS.json")) + sorted(OUT.glob("*/*/*/CANDIDATES.jsonl"))
    extras.extend(sorted(OUT.glob("*/RESULT.json")))
    link = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console, *extras])
    index = indexer.indexed_members(base, link, token)
    for path in [*extras, result if result.is_file() else result.with_name("FAILURE.json")]:
        proof = binder.bound_git(base, path, link)
        name = str(path.relative_to(ROOT))
        assert index[name] == proof["git_readback"]["files"][name]
    data = base.read(result)
    assert set(data["roots"]) == set(SCOPES) and data["new_vehicle_steps"] == data["new_physical_replay_steps"] == 0


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
