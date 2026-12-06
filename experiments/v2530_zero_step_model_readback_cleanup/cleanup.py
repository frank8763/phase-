"""Remove two exact, independently remote-verified non-input duplicates."""
from datetime import datetime, timezone
import importlib.util
import io
import json
import os
from pathlib import Path
import subprocess
import tarfile
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT/"experiments", ROOT/"runs"
OUT = RUNS/HERE.name
WAVE = "phase-v2530-zero-step-model-readback-cleanup"
PRIOR_WAVE = "phase-v2528-heldout-dynamic-departure-forecast"
PHASES = ("near_wall_at_start", "away_from_wall_at_start")


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def verified_blob(base, receipt, token, member):
    record = base.record
    proof = base.read(receipt)
    assert proof["verified_blocks"] and proof["verified_members"]
    release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
    assets = {asset["name"]: asset for asset in release["assets"]}
    index = record.get_bytes(assets["ROUND.INDEX.json"], token)
    asset = assets["ROUND.tar.gz"]
    url = f"https://api.github.com/{record.API}/releases/assets/{asset['id']}?phase_read={time.time_ns()}"
    payload = record.asset_transfer(url, target="/dev/stdout")
    assert len(payload) == asset["size"]
    sha = record.transport.sha
    assert sha(index) == proof["index_sha256"] and sha(payload) == proof["archive_sha256"]
    index = json.loads(index)
    assert len(payload) == proof["archive_bytes"] == index["bytes"]
    for row in index["blocks"]:
        chunk = payload[row["offset"]:row["offset"]+row["bytes"]]
        assert len(chunk) == row["bytes"] and sha(chunk) == row["sha256"]
    members = {row["name"]: row for row in index["members"]}
    with tarfile.open(fileobj=io.BytesIO(payload), mode="r:gz") as archive:
        assert len(archive.getnames()) == len(members) == proof["verified_members"]
        assert set(archive.getnames()) == set(members)
        for row in archive.getmembers():
            assert row.isfile() and row.size == members[row.name]["bytes"]
            assert sha(archive.extractfile(row).read()) == members[row.name]["sha256"]
    return proof["release_id"], members[member]["sha256"]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    marker = RUNS/"v2528_heldout_dynamic_departure_forecast/QUEUE_EXIT"
    deadline = time.monotonic()+900
    while not marker.is_file():
        assert time.monotonic() < deadline
        assert subprocess.run(["systemctl", "--user", "is-active", "--quiet", PRIOR_WAVE+".service"]).returncode == 0
        time.sleep(5)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    binding = load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    record = base.record
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    attempt = RUNS/"v2524_heldout_dynamic_short_bootstrap"
    anchors = RUNS/"v2522_heldout_dynamic_zero_admission"
    load(EXP/"v2417_a_uncertainty_attribution/dispatch.py").verify_closed(attempt)
    once = OUT/"QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    prior = RUNS/"v2529_zero_step_model_duplicate_cleanup"
    assert (prior/"QUEUE_EXIT").read_text().strip() == "1"
    assert not (prior/"VERIFIED_CLEANUP_PLAN.json").exists()
    sources = [once, marker, HERE/"PROTOCOL.md", HERE/"cleanup.py",
               OUT/"PREVIOUS_READBACK.console", prior/"QUEUE_EXIT"]
    candidates = []
    for phase in PHASES:
        sub = phase.replace("_", "-")
        receipt = helper.receipt("phase-v2524-heldout-dynamic-short-bootstrap-"+sub)
        failure = attempt/phase/"drive/FAILURE.json"
        binding.bound_git(base, failure, receipt)
        assert base.read(failure)["physical_steps"] == 0
        path = attempt/phase/"drive/vehicle/scene_model.mjb"
        anchor = anchors/phase/"REFERENCE/drive/vehicle/scene_model.mjb"
        assert path.resolve(strict=True) == path and anchor.resolve(strict=True) == anchor
        assert subprocess.run(["git", "ls-files", "--error-unmatch", "--", str(path.relative_to(ROOT))],
                              capture_output=True).returncode == 1
        assert path.stat().st_nlink == 1 and anchor.stat().st_nlink == 1
        identity = record.signature(path)
        retained = record.signature(anchor)
        release_id, expected = verified_blob(base, receipt, token, str(path.relative_to(ROOT)))
        assert identity["sha256"] == retained["sha256"] == expected
        assert identity["bytes"] == retained["bytes"] and (identity["device"],identity["inode"]) != (
            retained["device"],retained["inode"])
        candidates.append({"release_id": release_id, "candidate": identity, "retained": retained})
        sources.extend((failure, receipt))
    (OUT/"drive").mkdir()
    plan = OUT/"VERIFIED_CLEANUP_PLAN.json"
    record.save(plan, record.transport.encoded(candidates))
    with base.locks():
        for row in candidates:
            for name in ("candidate", "retained"):
                identity = row[name]
                assert record.signature(ROOT/identity["path"]) == identity
        for row in candidates:
            (ROOT/row["candidate"]["path"]).unlink()
    record.save(OUT/"drive/RESULT.json", record.transport.encoded({
        "cleared_entries": candidates,
        "previous_remote_readback_reconfirmed": True,
        "reclaimed_allocated_bytes": sum(row["candidate"]["allocated"] for row in candidates),
        "new_global_credit": 0, "new_physical_steps": 0,
    }))
    helper.publish(base, "readout", OUT, [*sources, plan])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
