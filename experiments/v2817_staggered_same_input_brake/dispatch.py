"""Freeze and run the bounded two-root saved-input diagnostic."""
from datetime import datetime, timezone
from pathlib import Path
import os
import runpy
from types import SimpleNamespace


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
OUT = RUNS / HERE.name
PREP = "v2816_staggered_refusal_pair_inputs"
WAVE = "phase-v2817-staggered-same-input-brake"


def load(scope, file="dispatch.py"):
    return SimpleNamespace(**runpy.run_path(str(EXP / scope / file)))


def main():
    assert os.sched_getaffinity(0) == {5}
    base = load("v2323_global_static_pair")
    helper = load("v2371_b_shifted_phase_pairs")
    indexer = load("v2434_b_factorial_certificate")
    verify = load("v2783_south_rpp_terminal_bank").verify_members
    freeze = load("v2450_a_bounded_causal_timing_transfer").git_scope
    helper.publish.__globals__.update(OUT=OUT, HERE=HERE, WAVE=WAVE)
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()

    inherited, anchors = {}, []
    previous = (
        ("v2813_staggered_common_delay_references", "phase-v2813-staggered-common-delay-references-summary"),
        ("v2716_north_matched_shorter_commitment", "phase-v2716-north-matched-shorter-commitment-summary"),
    )
    for scope, tag in previous:
        source = RUNS / scope / "SOURCE_READBACK.json"
        receipt = helper.receipt(tag)
        inherited.update(verify(base, indexer, token, receipt, [source]))
        old = base.read(source)["files"]
        if scope.startswith("v2813"):
            inherited.update(old)
        else:
            periodic = "experiments/v2361_crossing_periodic_constraint_tube/tube.py"
            inherited[periodic] = old[periodic]
        anchors.extend((source, receipt))
    input_path = RUNS / PREP / "INPUT_READINESS.json"
    index_path = RUNS / PREP / "RELEASE_INDEX_READBACK.json"
    fixtures, indexes = base.read(input_path)["fixtures"], base.read(index_path)
    assert {phase: row["native_tick"] for phase, row in fixtures.items()} == {"positive": 8320, "negative": 8290}
    for phase, fixture in fixtures.items():
        index = indexes[phase]
        receipt = ROOT / index["receipt"]
        proof = base.read(receipt)
        assert proof["release_id"] == index["release_id"] == fixture["release_id"]
        assert proof["index_sha256"] == index["index_sha256"] == fixture["index_sha256"]
        assert all(index["files"][name] == sha for name, sha in fixture["files"].items())
        for name, sha in fixture["files"].items():
            assert inherited.setdefault(name, sha) == sha, name
        anchors.append(receipt)
    for name, sha in inherited.items():
        assert record.transport.sha((ROOT / name).read_bytes()) == sha, name

    once, owner, source = (OUT / name for name in ("QUEUE.once", "OWNED_CHILD", "SOURCE_READBACK.json"))
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")
    owner.touch(exist_ok=False)
    files = [HERE / name for name in ("PROTOCOL.md", "dispatch.py", "run.py")]
    files.extend((EXP / PREP / "PROTOCOL.md", EXP / PREP / "prepare.py", input_path, index_path, *anchors, once))
    freeze(base, record, files, "Freeze two archived staggered refusal roots for matched brake proofs", source, inherited)

    gate, held = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert "V2817" in gate.read_text() and not held.exists()
        gate.rename(held)
    try:
        console = helper.invoke(base, "refusal-pair", "capture", 900)
    finally:
        with base.locks():
            assert not gate.exists()
            held.rename(gate)
    result = OUT / "drive/RESULT.json"
    receipt = helper.publish(base, "readout", OUT, [*files, source, owner, console])
    if not result.is_file():
        verify(base, indexer, token, receipt, [OUT / "drive/FAILURE.json"])
        raise RuntimeError("The one-shot worker did not return a paired certificate ledger")
    verify(base, indexer, token, receipt, [result])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
