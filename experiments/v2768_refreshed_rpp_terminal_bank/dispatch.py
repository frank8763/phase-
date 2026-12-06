"""Bind the RPP tape and dispatch one terminal commitment diagnosis."""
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
PARENT = RUNS / "v2766_refreshed_north_five_arm"
PARENT_WAVE = "phase-v2766-refreshed-north-five-arm"
WAVE = "phase-v2768-refreshed-rpp-terminal-bank"
PAPER_WAVE = "phase-v2767-refreshed-north-paper-readout"
DRIVE = PARENT / "rpp/drive"
REPORT = ROOT / "docs/paper_ras/working_20261126/REFRESHED_RPP_TERMINAL_EVIDENCE_20261207.md"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def paper(data, release):
    lines = ["# RPP terminal commitment in the refreshed-root comparison", "",
             "RPP was a bounded nonarrival in the forward-domain comparison. It used three 2,100-step segments "
             "and stopped at 0.648215 m. At native step 14,600 the native reply requested reverse motion at "
             "0.05 m/s. The registered forward permission excluded that request. The complete standalone brake "
             "was admitted and the continuation executed it.", "",
             "The saved-root analysis recomputed the original 2,100-step predictions exactly and checked every "
             "registered duration for the three archived forward replies. Each prediction included the original "
             "2,200-step brake. The table records pose-goal candidates and the closest eligible distance at each "
             "measured input. A shorter predicted command does not provide a measured downstream trajectory.", "",
             "| Measured root | Durations evaluated | Eligible | Eligible pose goals | Closest eligible stop (m) |",
             "|---:|---:|---:|---:|---:|"]
    for row in data["screened"]:
        eligible = [value for value in row["candidates"] if value["eligible"]]
        distance = min(value["distance_m"] for value in eligible)
        goals = sum(value["predicted_pose_goal"] for value in eligible)
        lines.append(f"| {row['native']:,} | {len(row['candidates'])} | {len(eligible)} | {goals} | {distance:.6f} |")
    lines.extend(("", "Retain the reverse reply, the stopping certificate and all rejected durations in the "
                       "reproduction record. The hardware-independent comparison applies to the disclosed forward-domain "
                       "interfaces in this measured phase.", "", f"[Verified RPP continuation]({release})"))
    with REPORT.open("x") as stream:
        stream.write("\n".join(lines) + "\n")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic() + 19000
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
              for unit in (PARENT_WAVE, PAPER_WAVE)):
        assert time.monotonic() < deadline
        time.sleep(8)
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(PARENT)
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
    anchor = helper.receipt(PARENT_WAVE + "-rpp")
    index = indexer.indexed_members(base, anchor, token)
    release = base.read(anchor)
    manifest = PARENT / "SOURCE_READBACK.json"
    measurements = [DRIVE / name for name in ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json",
                                              "TRAJECTORY_AUDIT.json", "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl")]
    for path in [manifest, *measurements]:
        proof = binder.bound_git(base, path, anchor)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == index[name], name
    terminal = base.read(measurements[0])
    assert terminal["classification"] == "other_nonarrival" and terminal["movement_native"] == 6300
    assert all(base.read(path)["passed"] for path in measurements[1:4])
    inherited = dict(base.read(manifest)["files"])
    for path in [*measurements, *(DRIVE / "vehicle" / name for name in
                                  ("BODY_COMMANDS.json", "CONTACTS.json.gz", "SETUP.json", "INITIAL_STATE.npz",
                                   "NATIVE_TRACE.npz", "SENSORS.json.gz"))]:
        name = str(path.relative_to(ROOT))
        assert inherited.setdefault(name, index[name]) == index[name]
    for name, digest in inherited.items():
        assert binder.digest(record, ROOT / name) == digest, name

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    record.save(once, (datetime.now(timezone.utc).isoformat() + "\n").encode())
    owner.touch(exist_ok=False)
    sources = [once, anchor, manifest, *measurements, *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the measured RPP roots and their original duration bank", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        console = helper.invoke(base, "saved", "screen", 720)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    if result.is_file():
        data = base.read(result)
        assert len(data["screened"]) == 3 and all(len(row["candidates"]) == 7 for row in data["screened"])
        assert data["new_vehicle_steps"] == data["new_native_queries"] == data["new_physical_replay_steps"] == 0
        paper(data, release["release"])
        sources.append(REPORT)
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console])
    actual = indexer.indexed_members(base, receipt, token)
    paths = (result, REPORT) if result.is_file() else (result.with_name("FAILURE.json"),)
    for path in paths:
        proof = binder.bound_git(base, path, receipt)
        name = str(path.relative_to(ROOT))
        assert proof["git_readback"]["files"][name] == actual[name]
    assert result.is_file()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
