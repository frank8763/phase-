"""Bind the verified Phase paper readout and archive it on the follow-up ref."""

import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
PAPER = ROOT / "docs/paper_ras/working_20261126"
OUT = RUNS / HERE.name
PARENT = "6f35c9bff73a83d609cc835ffc36d4f7e3fa4982"
TAG = "phase-v2835-paper-evidence-readout-20261207"
FILES = (
    HERE / "PROTOCOL.md",
    HERE / "archive.py",
    PAPER / "MANUSCRIPT.md",
    PAPER / "NORTH_STAGGERED_REFERENCE_REPRODUCIBILITY_20261207.md",
    PAPER / "DYNAMIC_METHOD_DISPOSITIONS_20261207.md",
    PAPER / "figures/dynamic_matched_phase_dispositions.pdf",
    PAPER / "figures/dynamic_matched_phase_dispositions.svg",
    PAPER / "figures/plot_dynamic_phase_dispositions.py",
)
SOURCES = (
    ("phase-v2830-dynamic-comparison-paper-paper-20261206", 471870408,
     "v2830_dynamic_comparison_paper"),
    ("phase-v2834-staggered-terminal-readback-screen-readout-20261206", 471898564,
     "v2834_staggered_terminal_readback_screen"),
)


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    base = load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    transport = load(ROOT / "experiments/v2833_staggered_terminal_unused_screen/git_transport.py")
    transport.read_small_assets(record)
    load(ROOT / "experiments/v2727_new_layout_native_qualification/transport_recovery.py").retry_asset_upload(record)
    proof = RUNS / f"{TAG}-transport"
    assert not OUT.exists() and not proof.exists()

    verified = {}
    receipts = []
    for label, release, scope in SOURCES:
        receipt = RUNS / f"{label}-transport/REMOTE_CLOSURE.json"
        closure = base.read(receipt)
        result = RUNS / scope / "drive/RESULT.json"
        name = str(result.relative_to(ROOT))
        digest = record.transport.sha(result.read_bytes())
        assert closure["release_id"] == release and closure["verified_members"] > 0
        assert digest == closure["git_readback"]["files"][name]
        verified[scope] = {"git": closure["git_readback"]["commit"], "release": closure["release"],
                           "result": name, "sha256": digest}
        receipts.append(receipt)

    with base.locks():
        run = record.transport.run
        start = run(["git", "rev-parse", "HEAD"]).stdout.decode().strip()
        remote = run(["git", "ls-remote", "--heads", "origin", record.REF], timeout=20).stdout.decode().split()
        assert start == PARENT and remote == [PARENT, record.REF]
        assert not run(["git", "diff", "--cached", "--name-only"]).stdout
        result = OUT / "drive/RESULT.json"
        result.parent.mkdir(parents=True, exist_ok=False)
        record.save(result, record.transport.encoded({
            "sources": verified, "new_vehicle_steps": 0, "new_native_queries": 0,
            "new_physical_replay_steps": 0, "new_formal_assignments": 0,
        }))
        files = [*FILES, *receipts, result]
        record.sync(files, "Archive the verified Phase paper readout")
        record.archive(OUT, TAG, extra=files)
        closure = base.read(proof / "REMOTE_CLOSURE.json")
        assert closure["verified_members"] == len(files)
        assert all(closure["git_readback"]["files"][str(path.relative_to(ROOT))] ==
                   record.transport.sha(path.read_bytes()) for path in files)
    record.save(OUT / "QUEUE_EXIT", b"0\n")


if __name__ == "__main__":
    main()
