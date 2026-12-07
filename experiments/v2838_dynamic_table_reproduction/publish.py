"""Archive the standalone Phase reproduction package and its verification."""
import importlib.util
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2838_dynamic_table_reproduction"
PAPER = ROOT / "docs/paper_ras/working_20261126"
PARENT = "e26a9df080b36c91102e12aaa346cf8c17df3ecf"
TAG = "phase-v2838-dynamic-table-reproduction-20261207"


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
    assert evidence["source_archives"] == 6 and evidence["layout_and_phase_tables_exact"]
    assert evidence["method_totals_exact"] and evidence["modified_index_rejected"]
    assert all(evidence[key] == 0 for key in ("new_vehicle_steps", "new_native_queries",
                                               "new_physical_replay_steps", "new_formal_assignments"))
    proof = ROOT / "runs" / f"{TAG}-transport"
    here = Path(__file__).resolve().parent
    manifest = base.read(here / "SOURCES.json")
    files = [result, Path(__file__).resolve(), PAPER / "NORTH_STAGGERED_REFERENCE_REPRODUCIBILITY_20261207.md"]
    for name, digest in evidence["artifact_sha256"].items():
        path = ROOT / name
        assert record.transport.sha(path.read_bytes()) == digest
        files.append(path)
    for row in manifest["layouts"]:
        path = (here / row["receipt"]).resolve()
        assert path.is_relative_to(ROOT / "runs")
        assert record.transport.sha(path.read_bytes()) == row["receipt_sha256"]
        files.append(path)
    with base.locks():
        head = record.transport.run(["git", "rev-parse", "HEAD"]).stdout.decode().strip()
        remote = record.transport.run(["git", "ls-remote", "--heads", "origin", record.REF], timeout=18)
        assert head == PARENT and remote.stdout.decode().split() == [PARENT, record.REF]
        assert not proof.exists()
        record.sync(files, "Archive the standalone six-layout Phase table reproduction package")
        record.archive(OUT, TAG, extra=files)
        closure = base.read(proof / "REMOTE_CLOSURE.json")
        assert closure["verified_members"] == len(files)
        assert all(closure["git_readback"]["files"][str(path.relative_to(ROOT))] ==
                   record.transport.sha(path.read_bytes()) for path in files)
    record.save(OUT / "QUEUE_EXIT", b"0\n")


if __name__ == "__main__":
    main()
