"""Archive the compact Phase review manuscript and source bindings."""
import importlib.util
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2849_compact_manuscript"
PAPER = ROOT / "docs/paper_ras/working_20261126"
PARENT = "d7a7011fe891e98ffdebe796fda3821484e99945"
TAG = "phase-v2849-compact-manuscript-20261207"


def main():
    assert os.sched_getaffinity(0) == {5}
    spec = importlib.util.spec_from_file_location("archive", ROOT / "experiments/v2835_paper_evidence_readout/archive.py")
    prior = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(prior)
    base = prior.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    transport = prior.load(ROOT / "experiments/v2833_staggered_terminal_unused_screen/git_transport.py")
    transport.read_small_assets(record)
    prior.load(ROOT / "experiments/v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    result = OUT / "drive/RESULT.json"
    evidence = base.read(result)
    assert evidence["source_git"] == PARENT and evidence["source_release_id"] == 471996458
    source = ROOT / evidence["source_receipt"]
    closure = base.read(source)
    assert closure["release_id"] == evidence["source_release_id"]
    assert closure["git_readback"]["commit"] == PARENT
    draft = ROOT / evidence["draft"]
    assert record.transport.sha(draft.read_bytes()) == evidence["draft_sha256"]
    assert record.transport.sha((PAPER / "MANUSCRIPT.md").read_bytes()) == evidence["full_source_sha256"]
    for item in evidence["sources"].values():
        assert record.transport.sha((ROOT / item["path"]).read_bytes()) == item["sha256"]
    assert all(evidence[key] == 0 for key in ("new_vehicle_steps", "new_native_queries",
                                               "new_physical_replay_steps", "new_formal_assignments"))
    proof = ROOT / "runs" / f"{TAG}-transport"
    files = [result, Path(__file__).resolve(), draft, source]
    with base.locks():
        head = record.transport.run(["git", "rev-parse", "HEAD"]).stdout.decode().strip()
        remote = record.transport.run(["git", "ls-remote", "--heads", "origin", record.REF], timeout=18)
        assert head == PARENT and remote.stdout.decode().split() == [PARENT, record.REF]
        assert not proof.exists()
        record.sync(files, "Archive the compact Phase manuscript for author review")
        record.archive(OUT, TAG, extra=files)
        closure = base.read(proof / "REMOTE_CLOSURE.json")
        assert closure["verified_members"] == len(files)
        assert all(closure["git_readback"]["files"][str(path.relative_to(ROOT))] ==
                   record.transport.sha(path.read_bytes()) for path in files)
    record.save(OUT / "QUEUE_EXIT", b"0\n")


if __name__ == "__main__":
    main()
