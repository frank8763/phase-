"""Bind both reserved-route pairs and publish their figure, methods and outcomes."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2594-vertical-reserved-commitment-paper-readout"
PAIR = RUNS / "v2593_vertical_reserved_east_commitment_pair"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (PAIR, RUNS / "v2585_vertical_reserved_west_actual_terminal_extension",
                  RUNS / "v2586_vertical_reserved_west_terminal_matched_short"):
        assert (scope / "QUEUE.once").is_file()
        closed(scope)
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    binder = load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    result = OUT / "drive/RESULT.json"
    evidence = base.read(result)
    assert evidence["passed"] and len(evidence["pairs"]) == 2 and evidence["new_formal_outcomes"] == 0
    methods = ("NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz")
    files = [HERE / name for name in ("PROTOCOL.md", "render.py", "publish.py")]
    files.append(ROOT / "docs/PHASE_VERTICAL_RESERVED_MATCHED_PHASES_20261206.md")
    sources = {}

    def bind(tag, metadata, scope=None):
        receipt = helper.receipt(tag)
        files.append(receipt)
        proof = base.read(receipt)
        members = indexer.indexed_members(base, receipt, token)
        bound = {}
        for path in metadata:
            binder.bound_git(base, path, receipt)
            files.append(path)
            bound[str(path.relative_to(ROOT))] = binder.digest(record, path)
        if scope is not None:
            for name in methods:
                path = scope / "vehicle" / name
                relative = str(path.relative_to(ROOT))
                assert binder.digest(record, path) == members[relative], relative
                bound[relative] = members[relative]
        sources[tag] = {"release_id": proof["release_id"], "archive_sha256": proof["archive_sha256"], "files": bound}

    original = RUNS / "v2549_vertical_full_stop_reference"
    for phase in ("east", "west"):
        task = original / f"horizontal_{phase}_limit/TASK.json"
        bind(f"phase-v2549-vertical-full-stop-reference-horizontal-{phase}-limit-full-stop", (task,))
    east_long = PAIR / "long/drive"
    east_short = PAIR / "short/drive"
    static = RUNS / "v2579_vertical_local_reserve_static_reference/SUMMARY/drive/RESULT.json"
    bind("phase-v2579-vertical-local-reserve-static-reference-summary", (static,))
    selection = PAIR / "SELECTION.json"
    bind("phase-v2593-vertical-reserved-east-commitment-pair-summary", (selection, PAIR / "SUMMARY/drive/RESULT.json"))
    west_long = RUNS / "v2585_vertical_reserved_west_actual_terminal_extension/long/drive"
    west_short = RUNS / "v2586_vertical_reserved_west_terminal_matched_short/short/drive"
    audits = ("RESULT.json", "REPLAY.json", "INDEPENDENT_AUDIT.json", "CAUSAL_AUDIT.json", "TRAJECTORY_AUDIT.json")
    for tag, scope in (("phase-v2593-vertical-reserved-east-commitment-pair-long-physical", east_long),
                       ("phase-v2593-vertical-reserved-east-commitment-pair-short-physical", east_short),
                       ("phase-v2585-vertical-reserved-west-actual-terminal-extension-long-physical", west_long),
                       ("phase-v2586-vertical-reserved-west-terminal-matched-short-short-physical", west_short)):
        metadata = tuple(scope / name for name in audits)
        bind(tag, metadata, scope)
        assert all(base.read(path)["passed"] for path in metadata)
    for name, sha in evidence["figures"].items():
        assert binder.digest(record, OUT / "drive" / name) == sha

    assert (ROOT / "REVIEW_PENDING").is_file()
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    proof = OUT / "SOURCE_READBACK.json"
    record.save(proof, record.transport.encoded({"sources": sources, "new_physical_steps": 0}))
    sealed = helper.publish(base, "readout", OUT, [*files, once, proof])
    binder.bound_git(base, result, sealed)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
