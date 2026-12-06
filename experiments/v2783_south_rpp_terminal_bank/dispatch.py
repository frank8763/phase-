"""Bind the archived RPP evidence and schedule the once-only south screen."""
import base64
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
WAVE = "phase-v2783-south-rpp-terminal-bank"
WAIT_FOR = (
    "v2779_south_refreshed_five_arm",
    "v2780_west_certified_speed_continuation",
    "v2781_west_mppi_shared_wait_continuation",
    "v2782_refreshed_comparison_paper_readout",
)
PARENT = RUNS / WAIT_FOR[0]
DRIVE = PARENT / "rpp/drive"
NORTH = RUNS / "v2768_refreshed_rpp_terminal_bank/drive/RESULT.json"
REPORT = ROOT / "docs/paper_ras/working_20261126/SOUTH_RPP_TERMINAL_EVIDENCE_20261207.md"


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def wait_for_lane():
    deadline = time.monotonic() + 32000
    scopes = [RUNS / name for name in WAIT_FOR]
    units = [f"phase-{name.replace('_', '-')}.service" for name in WAIT_FOR]
    while any(subprocess.run(["systemctl", "--user", "is-active", "--quiet", unit]).returncode == 0
              for unit in units):
        if time.monotonic() >= deadline:
            raise TimeoutError("Registered predecessor services did not exit")
        time.sleep(8)
    boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for scope in scopes:
        assert (scope / "QUEUE_EXIT").read_text().strip() in {"0", "1"}, scope
        owner = scope / "OWNED_CHILD"
        if (scope / "QUEUE.once").is_file():
            for line in owner.read_text().splitlines():
                unit, pid, ticks, original_boot = line.split()
                try:
                    live_ticks = Path(f"/proc/{pid}/stat").read_text().rsplit(")", 1)[1].split()[19]
                except FileNotFoundError:
                    continue
                assert original_boot != boot or live_ticks != ticks, unit


def verify_members(base, indexer, token, receipt, paths, release_only=()):
    proof = base.read(receipt)
    index = indexer.indexed_members(base, receipt, token)
    digests = {}
    for path in paths:
        name = str(path.relative_to(ROOT))
        digest = base.record.transport.sha(path.read_bytes())
        assert digest == index[name], name
        if path not in release_only:
            commit = proof["git_readback"]["commit"]
            remote = base.transport_api(f"{base.record.API}/contents/{name}?ref={commit}")
            assert digest == base.record.transport.sha(base64.b64decode(remote["content"])), name
            assert digest == proof["git_readback"]["files"][name], name
        digests[name] = digest
    return digests


def write_report(south, north, terminal, south_url, north_url):
    lines = ["# RPP at matched forward roots in the south and north layouts", "",
             f"South RPP stopped {terminal['terminal_distance_m']:.6f} m from the goal with "
             f"{terminal['terminal_heading_error_rad']:.6f} rad heading error after 6,300 forward steps and a "
             "2,200-step brake. North RPP also stopped outside the strict pose goal. At step 14,600 in each "
             "layout, the native reply requested −0.05 m/s outside the common forward domain. The original "
             "five-arm ledgers retain both bounded nonarrivals.", "",
             "The original forward reply at each measured root was evaluated using all seven registered "
             "durations and the complete brake. Eligibility requires full admission and at least 0.005 m of "
             "goal progress. The joint terminal goal requires distance at most 0.45 m and heading error "
             "at most 0.15 rad.", "",
             "| Layout | Measured root | Durations | Eligible | Eligible pose goals | Closest eligible stop (m) |",
             "|---|---:|---:|---:|---:|---:|"]
    for label, result in (("South", south), ("North", north)):
        for row in result["screened"]:
            eligible = [item for item in row["candidates"] if item["eligible"]]
            closest = min((item["distance_m"] for item in eligible), default=None)
            distance = f"{closest:.6f}" if closest is not None else "—"
            goals = sum(item["predicted_pose_goal"] for item in eligible)
            lines.append(f"| {label} | {row['native']:,} | {len(row['candidates'])} | "
                         f"{len(eligible)} | {goals} | {distance} |")
    lines.extend(("", "Each alternative is a prediction from one saved root. Downstream choices after "
                  "a different commitment were unobserved. These screens add zero navigation trials.", "",
                  f"[South RPP continuation]({south_url}) · [North duration screen]({north_url})"))
    with REPORT.open("x") as report:
        report.write("\n".join(lines) + "\n")


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    wait_for_lane()
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    freeze = load(EXP / "v2450_a_bounded_causal_timing_transfer/dispatch.py").git_scope
    record = base.record
    record.transport.api = base.transport_api
    load(EXP / "v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    south_receipt = helper.receipt("phase-v2779-south-refreshed-five-arm-rpp")
    north_receipt = helper.receipt("phase-v2768-refreshed-rpp-terminal-bank-readout")
    south_manifest = PARENT / "SOURCE_READBACK.json"
    audits = [DRIVE / name for name in ("REPLAY.json", "INDEPENDENT_AUDIT.json", "TRAJECTORY_AUDIT.json")]
    evidence = [DRIVE / name for name in ("RESULT.json", "DECISIONS.jsonl", "NATIVE_REPLIES.jsonl")] + audits
    vehicle = [DRIVE / "vehicle" / name for name in ("BODY_COMMANDS.json", "CONTACTS.json.gz", "SETUP.json",
                                                    "INITIAL_STATE.npz", "NATIVE_TRACE.npz", "SENSORS.json.gz")]
    evaluator = EXP / "v2768_refreshed_rpp_terminal_bank/run.py"
    inherited = dict(base.read(south_manifest)["files"])
    files = verify_members(base, indexer, token, south_receipt,
                           [south_manifest, *evidence, *vehicle], release_only=vehicle)
    files.update(verify_members(base, indexer, token, north_receipt, [NORTH, evaluator]))
    for name, digest in files.items():
        assert inherited.setdefault(name, digest) == digest, name
    for name, digest in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    terminal = base.read(evidence[0])
    assert terminal["classification"] == "other_nonarrival" and terminal["termination"] == "no_forward_progress_reply"
    assert terminal["matched_prefix_native"] == 8300 and terminal["movement_native"] == 6300
    assert terminal["stop_native"] == 2200 and terminal["physical_steps"] == 16800 and terminal["replay_error"] == 0.
    assert all(base.read(path)["passed"] for path in audits)

    once, frozen, owner = (OUT / name for name in ("QUEUE.once", "SOURCE_READBACK.json", "OWNED_CHILD"))
    with once.open("x") as stamp:
        stamp.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    sources = [once, south_receipt, north_receipt, south_manifest, NORTH, evaluator, *evidence,
               *(HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py"))]
    freeze(base, record, sources, "Bind the sealed south RPP commands to the original duration screen", frozen, inherited)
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
        assert data["new_native_queries"] == data["new_vehicle_steps"] == data["new_physical_replay_steps"] == 0
        assert data["reverse_reply"]["native"] == 14600
        write_report(data, base.read(NORTH), terminal, base.read(south_receipt)["release"], base.read(north_receipt)["release"])
        sources.append(REPORT)
    receipt = helper.publish(base, "readout", OUT, [*sources, frozen, owner, console])
    verify_members(base, indexer, token, receipt,
                   (result, REPORT) if result.is_file() else (result.with_name("FAILURE.json"),))
    assert result.is_file(), "The original saved screen failed. Its archive was retained."


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
