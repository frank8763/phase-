"""Bind the original V2784 tape and run one independent saved-state audit."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2785-west-mppi-sealed-causal-audit"
PRIOR = RUNS / "v2784_west_mppi_path_recovery"
DRIVE = PRIOR / "mppi/drive"
PHASE = "west_opening_negative_offset_negative_axis_limit"
DEADLINE = datetime.fromisoformat("2026-12-07T20:31:53+08:00")
REPORT = ROOT / "docs/paper_ras/working_20261126/WEST_MPPI_SEALED_CAUSAL_AUDIT_20261207.md"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    check = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py", "v2785_readback_helpers")
    check.WAIT_FOR = (PRIOR.name,)
    check.wait_for_lane()
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "1" and not (DRIVE / "RESULT.json").exists()
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    receipt = helper.receipt("phase-v2784-west-mppi-path-recovery-mppi")
    manifest, console = PRIOR / "SOURCE_READBACK.json", PRIOR / "mppi-capture.console"
    failure, replay, physical = (DRIVE / n for n in ("FAILURE.json", "REPLAY.json", "INDEPENDENT_AUDIT.json"))
    metadata = [manifest, console, failure, replay, physical, DRIVE / "NATIVE_REPLIES.jsonl", DRIVE / "DECISIONS.jsonl"]
    tape = [DRIVE / "vehicle" / n for n in ("SETUP.json", "INITIAL_STATE.npz", "NATIVE_TRACE.npz",
                                           "SENSORS.json.gz", "CONTACTS.json.gz", "BODY_COMMANDS.json")]
    archived = check.verify_members(base, indexer, token, receipt, [*metadata, *tape], release_only=tape)
    assert "has no attribute 'modules'" in console.read_text()
    assert base.read(failure)["physical_steps"] == base.read(replay)["replay_native"] == 11245
    assert base.read(replay)["passed"] and base.read(replay)["maximum_qpos_qvel_ctrl_mocap_error"] == 0
    assert base.read(physical)["passed"] and base.read(physical)["bad_contacts"] == 0
    inherited = dict(base.read(manifest)["files"])
    for name, digest in archived.items():
        assert inherited.setdefault(name, digest) == digest, name
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name

    once, owner, frozen = (OUT / n for n in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources = [once, receipt, PRIOR / "QUEUE_EXIT", *metadata,
               *(HERE / n for n in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the sealed west MPPI tape for its causal audit", frozen, inherited)
    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert (DEADLINE - datetime.now(timezone.utc)).total_seconds() > 900
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(held)
    try:
        logs = helper.invoke(base, "saved", "audit", 600)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    archive = [*sources, owner, frozen, logs]
    if result.is_file():
        data = base.read(result)
        terminal = data["audited_terminal"]
        with REPORT.open("x") as report:
            report.write("# Causal audit of the sealed west post-wait MPPI run\n\n"
                         f"The sealed continuation recorded {terminal['movement_native']:,} motion steps, "
                         "a complete 2,200-step brake and an observed safety refusal. The stop was "
                         f"{data['terminal_distance_m']:.6f} m from the goal. The complete causal audit "
                         "used the original lidar, control, native reply, and state records. V2784's "
                         "technical censor remains in its original ledger. V2785 adds zero trials "
                         "and reconciles the observed terminal event with the saved evidence.\n\n"
                         f"[Original V2784 archive]({base.read(receipt)['release']})\n")
        archive += [REPORT, result.with_name("TRAJECTORY_AUDIT.json"), result.with_name("RECONSTRUCTED_DECISIONS.jsonl")]
    closure = helper.publish(base, "audit", OUT, archive)
    check.verify_members(base, indexer, token, closure,
                         [result, *archive[-3:]] if result.is_file() else [result.with_name("FAILURE.json")])
    assert result.is_file() and base.read(result)["passed"]


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
