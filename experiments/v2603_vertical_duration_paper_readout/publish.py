"""Bind both pairs, their measured evidence, and the manuscript source."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
WAVE = "phase-v2603-vertical-duration-paper-readout"
SHORT = RUNS / "v2602_vertical_native_2600_pair"
LONG = RUNS / "v2599_vertical_native_matched_commitment"
SHORT_TAG = "phase-v2602-vertical-native-2600-pair"
LONG_TAG = "phase-v2599-vertical-native-matched-commitment"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closed = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed
    for scope in (SHORT, LONG):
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
    assert evidence["passed"] and evidence["new_formal_assignments"] == 0
    assert set(evidence["arms"]) == {"west-rpp", "west-dwa"}
    sources = [HERE / "PROTOCOL.md", HERE / "render.py", HERE / "publish.py"]
    sources.extend(ROOT / path for path in ("docs/paper_ras/working_20261126/MANUSCRIPT.md",
                   "docs/PHASE_VERTICAL_NATIVE_MATCHED_COMMITMENT_20261206.md"))
    for name, sha in evidence["figures"].items():
        path = OUT / "drive" / name
        assert binder.digest(record, path) == sha
        sources.append(path)
    bindings = {}

    def bind(tag, metadata, trace=None):
        receipt = helper.receipt(tag)
        proof = base.read(receipt)
        indexed = indexer.indexed_members(base, receipt, token)
        sources.extend((receipt, *metadata))
        for path in metadata:
            binder.bound_git(base, path, receipt)
        recorded = tuple(metadata)
        if trace is not None:
            recorded += tuple(trace / "vehicle" / name for name in (
                "NATIVE_TRACE.npz", "BODY_COMMANDS.json", "SENSORS.json.gz", "CONTACTS.json.gz"))
        files = {}
        for path in recorded:
            name = str(path.relative_to(ROOT))
            digest = binder.digest(record, path)
            assert indexed[name] == digest, name
            files[name] = digest
        bindings[tag] = {"release_id": proof["release_id"], "git": proof["git_readback"]["commit"],
                         "index_sha256": proof["index_sha256"], "files": files}

    bind(f"{SHORT_TAG}-summary", [SHORT / "SUMMARY/drive/RESULT.json"])
    bind(f"{SHORT_TAG}-preflight", [SHORT / "PRECHECK/drive/RESULT.json"])
    bind("phase-v2601-vertical-native-reserve-diagnosis-readout", [
        RUNS / "v2601_vertical_native_reserve_diagnosis/drive/RESULT.json"])
    for arm in evidence["arms"]:
        short, long = (scope / arm / "drive" for scope in (SHORT, LONG))
        bind(f"{SHORT_TAG}-{arm}-physical", [short / (name + ".json") for name in (
            "RESULT", "REPLAY", "INDEPENDENT_AUDIT", "CAUSAL_AUDIT", "TRAJECTORY_AUDIT")], short)
        terminal = "FAILURE" if arm == "west-rpp" else "RESULT"
        bind(f"{LONG_TAG}-{arm}-physical", [long / (name + ".json") for name in (
            terminal, "REPLAY", "INDEPENDENT_AUDIT", "DECISION")], long)
    readback, once = OUT / "SOURCE_READBACK.json", OUT / "QUEUE.once"
    record.save(readback, record.transport.encoded(bindings))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    receipt = helper.publish(base, "readout", OUT, [*sources, once, readback])
    for path in (result, *(OUT / "drive" / name for name in evidence["figures"])):
        binder.bound_git(base, path, receipt)


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
