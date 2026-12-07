"""Archive the Phase terminal refusal certificate readout."""
import importlib.util
import os
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "runs/v2840_dynamic_refusal_gate_readout"
PAPER = ROOT / "docs/paper_ras/working_20261126"
PARENT = "848310ef5e4c241494862ba84fe8d69edb3a973a"
TAG = "phase-v2840-dynamic-refusal-gate-readout-20261207"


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
    assert evidence["registered_arms"] == 60 and evidence["evaluated_refusal_arms"] == 37
    assert evidence["motion_certificates_rejected_by_actor_bound"] == 221
    assert evidence["standalone_brakes"] == {"actor": 7, "static": 1}
    assert all(evidence[key] == 0 for key in ("new_vehicle_steps", "new_native_queries",
                                               "new_physical_replay_steps", "new_formal_assignments"))
    proof = ROOT / "runs" / f"{TAG}-transport"
    files = [result, Path(__file__).resolve(), PAPER / "MANUSCRIPT.md",
             PAPER / "DYNAMIC_REFUSAL_GATE_EVIDENCE_20261207.md", Path(__file__).with_name("readout.py"),
             OUT / "INPUT_READBACK.json"]
    with base.locks():
        head = record.transport.run(["git", "rev-parse", "HEAD"]).stdout.decode().strip()
        remote = record.transport.run(["git", "ls-remote", "--heads", "origin", record.REF], timeout=18)
        assert head == PARENT and remote.stdout.decode().split() == [PARENT, record.REF]
        assert not proof.exists()
        record.sync(files, "Report limiting gates at the terminal Phase refusal decisions")
        record.archive(OUT, TAG, extra=files)
        closure = base.read(proof / "REMOTE_CLOSURE.json")
        assert closure["verified_members"] == len(files)
        assert all(closure["git_readback"]["files"][str(path.relative_to(ROOT))] ==
                   record.transport.sha(path.read_bytes()) for path in files)
    record.save(OUT / "QUEUE_EXIT", b"0\n")


if __name__ == "__main__":
    main()
