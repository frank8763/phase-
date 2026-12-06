"""Read back the measured evidence, then publish the manuscript and figure."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2597-vertical-axis-envelope-paper-readout"
AXIS = RUNS / "v2596_vertical_axis_envelope_physical"
AXIS_TAG = "phase-v2596-vertical-axis-envelope-physical"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    assert (ROOT / "REVIEW_PENDING").is_file() and (AXIS / "QUEUE.once").is_file()
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(AXIS)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    result = OUT / "drive/RESULT.json"
    report = base.read(result)
    assert report["passed"] and report["new_physical_steps"] == report["new_formal_outcomes"] == 0
    sources = [HERE / name for name in ("PROTOCOL.md", "render.py", "publish.py")]
    sources.extend(OUT / name for name in ("FIRST_FAILURE_EXIT", "INITIAL_PUBLISH.console"))
    sources.extend(ROOT / path for path in (
        "docs/PHASE_VERTICAL_RESERVED_MATCHED_PHASES_20261206.md", "docs/paper_ras/working_20261126/MANUSCRIPT.md"))
    sources.extend(OUT / "drive" / name for name in report["figures"])
    for name, sha in report["figures"].items():
        assert binder.digest(record, OUT / "drive" / name) == sha
    bindings = {}

    def bind(tag, *metadata, scope=None):
        receipt = helper.receipt(tag)
        proof = base.read(receipt)
        assert proof["verified_blocks"] >= 1 and proof["verified_members"] >= 1
        sources.extend((receipt, *metadata))
        indexed = indexer.indexed_members(base, receipt, token)
        hashes = {}
        for path in metadata:
            binder.bound_git(base, path, receipt)
            name = str(path.relative_to(ROOT))
            digest = binder.digest(record, path)
            assert indexed[name] == digest
            hashes[name] = digest
        if scope:
            for name in ("SETUP.json", "INITIAL_STATE.npz", "BODY_COMMANDS.json", "NATIVE_TRACE.npz",
                         "SENSORS.json.gz", "CONTACTS.json.gz"):
                path = scope / "vehicle" / name
                relative = str(path.relative_to(ROOT))
                digest = binder.digest(record, path)
                assert indexed[relative] == digest
                hashes[relative] = digest
        bindings[tag] = {"release_id": proof["release_id"], "archive_sha256": proof["archive_sha256"],
                         "index_sha256": proof["index_sha256"], "files": hashes}

    bind(f"{AXIS_TAG}-summary", AXIS / "SUMMARY/drive/RESULT.json")
    for phase in ("east", "west"):
        drive = AXIS / phase / "drive"
        bind(f"{AXIS_TAG}-{phase}-physical", *(drive / (name + ".json") for name in (
            "RESULT", "DECISION", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")), scope=drive)
    screen = RUNS / "v2595_vertical_causal_envelope_ablation/drive/RESULT.json"
    bind("phase-v2595-vertical-causal-envelope-ablation-readout", screen)
    filmed = RUNS / "v2594_vertical_reserved_commitment_paper_readout"
    bind("phase-v2594-vertical-reserved-commitment-paper-readout-readout", filmed / "drive/RESULT.json",
         filmed / "SOURCE_READBACK.json")

    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    readback = OUT / "SOURCE_READBACK.json"
    record.save(readback, record.transport.encoded({"sources": bindings, "new_physical_steps": 0}))
    closure = helper.publish(base, "readout", OUT, [*sources, once, readback])
    for path in (result, *(OUT / "drive" / name for name in report["figures"])):
        binder.bound_git(base, path, closure)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
