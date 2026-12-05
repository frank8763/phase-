"""Recover one immutable physical record and run the unused registered B legs."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
OUT = ROOT / "runs/v2375_b_remaining_phase_arms"
PRIOR = ROOT / "runs/v2373_b_shifted_phase_execution"
REGISTERED = ROOT / "experiments/v2371_b_shifted_phase_pairs"
KEY = "visible_crossing_B"
TAG = "phase-v2375-b-remaining-arms"


def prior_inputs(base, registered):
    record = base.record
    names = ("minus4-reference", "minus4-short", "summary")
    receipts = [registered.receipt(f"phase-v2373-b-shifted-execution-{name}") for name in names]
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    bound = {}
    required = [PRIOR / "minus4" / name for name in ("TASKS.json", "PREFLIGHT.json")]
    for label, receipt in zip(names, receipts, strict=True):
        proof = base.read(receipt)
        assert proof["verified_members"] > 0 and proof["verified_blocks"] > 0
        for path in required:
            name = str(path.relative_to(ROOT))
            if name in proof["git_readback"]["files"]:
                assert record.transport.sha(path.read_bytes()) == proof["git_readback"]["files"][name]
                bound[name] = proof["git_readback"]["files"][name]
        if label == "summary":
            continue
        release = base.transport_api(f"{record.API}/releases/{proof['release_id']}")
        asset, = [item for item in release["assets"] if item["name"] == "ROUND.INDEX.json"]
        raw = record.get_bytes(asset, token)
        assert record.transport.sha(raw) == proof["index_sha256"]
        index = json.loads(raw)
        assert index["sha256"] == proof["archive_sha256"]
        role = label.rsplit("-", 1)[1].upper()
        prefix = f"runs/v2373_b_shifted_phase_execution/minus4/{KEY}/{role}/drive/"
        for entry in index["members"]:
            name = entry["name"]
            if name.startswith(prefix):
                raw = (ROOT / name).read_bytes()
                assert len(raw) == entry["bytes"] and record.transport.sha(raw) == entry["sha256"], name
                bound[name] = entry["sha256"]
    assert all(str(path.relative_to(ROOT)) in bound for path in required)
    proof = OUT / "ACTUAL_INPUTS.json"
    record.save(proof, record.transport.encoded(bound))
    return [*receipts, proof]


def run_remaining(base, registered, source, states, deadline):
    record = base.record
    minus = OUT / "minus4"
    (minus / KEY).mkdir(parents=True, exist_ok=False)
    old = PRIOR / "minus4"
    (minus / KEY / "REFERENCE").symlink_to(old / KEY / "REFERENCE")
    task = minus / "CANDIDATE_TASKS.json"
    first = minus / "PREFLIGHT.json"
    record.save(task, (old / "TASKS.json").read_bytes())
    record.save(first, (old / "PREFLIGHT.json").read_bytes())
    assert base.read(first)["passed"]
    proof = OUT / "SOURCE_READBACK.json"
    prepared = [*source, task, first]
    with base.locks():
        record.sync(prepared, "Freeze the remaining B legs and exact supplemental short audit")
        record.save(proof, record.transport.encoded(record.readback(prepared)))
        record.save(minus / "SOURCE_READBACK.json", proof.read_bytes())
    recovery = OUT / "RECOVERY"
    (recovery / "drive").mkdir(parents=True)
    log = registered.invoke(base, "minus4", "recover-short", 180)
    receipt = registered.publish(base, "minus4-short-recovery", recovery, [*prepared, proof, log])
    terminal = recovery / "drive/RESULT.json"
    assert terminal.is_file() and base.read(terminal)["passed"]
    states["minus4"]["short_supplement"] = "safety_refusal_verified"
    gate = minus / "PAIR_READBACK.json"
    with base.locks():
        record.sync([receipt], "Bind the already recorded reference and short-arm causal recovery")
        record.save(gate, record.transport.encoded(record.readback([*prepared, receipt, terminal])))
    if time.monotonic()+900 > deadline:
        return
    states["minus4"]["LONG"] = "technical_censor"
    scope = minus / KEY / "LONG"
    log = registered.invoke(base, "minus4", "LONG", 720)
    remote = registered.publish(base, "minus4-long", scope, [*prepared, proof, gate, receipt, log])
    compare = registered.load(ROOT / "experiments/v2357_crossing_a_paired_commitment/dispatch.py")
    states["minus4"]["LONG"] = compare.classify(base, scope)
    if states["minus4"]["LONG"] == "technical_censor":
        return
    pair = minus / "PAIR"
    (pair / "drive").mkdir(parents=True)
    log = registered.invoke(base, "minus4", "compare", 90)
    registered.publish(base, "minus4-pair", pair, [receipt, remote, terminal, scope / "drive/RESULT.json", log])
    states["minus4"]["pair_verified"] = (pair / "drive/RESULT.json").is_file()
    if not states["minus4"]["pair_verified"]:
        return
    geometry = base.read(registered.SCREEN / "drive/RESULT.json")
    before, after = geometry["registered_conditions"]
    assert (before["phase_shift_s"], after["phase_shift_s"]) == (-4, 4)
    assert after["eligible_for_physical_reference"] and after["reference_task"]["seed"] == 10060101
    assert base.read(task)["tasks"][KEY] == before["reference_task"]
    registered.run_condition(base, "plus4", after["reference_task"], states["plus4"], source, deadline)


def main():
    assert os.sched_getaffinity(0) == {5}
    deadline = time.monotonic()+4500
    os.chdir(ROOT)
    spec = importlib.util.spec_from_file_location("phase_v2375_registered", REGISTERED / "dispatch.py")
    registered = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(registered)
    registered.OUT, registered.HERE, registered.WAVE = OUT, HERE, TAG
    base = registered.load(ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    old = base.read(PRIOR / "ASSIGNMENTS.json")
    assert old["minus4"] == {"reference": "arrival", "SHORT": "technical_censor", "LONG": "unexecuted", "pair_verified": False}
    assert old["plus4"] == {"reference": "unexecuted", "SHORT": "unexecuted", "LONG": "unexecuted", "pair_verified": False}
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    states = old
    proofs = prior_inputs(base, registered)
    source = [*proofs, PRIOR / "ASSIGNMENTS.json", registered.SCREEN / "drive/RESULT.json"]
    source += [registered.receipt("phase-v2371-b-shifted-phases-geometry"), REGISTERED / "run.py", REGISTERED / "dispatch.py"]
    source += [HERE / name for name in ("PROTOCOL.md", "run.py", "audit.py", "compare.py", "dispatch.py")]
    source += [ROOT / "experiments" / name for name in ("v2372_b_allocator_exact_audit/audit.py",
        "v2373_b_shifted_phase_execution/compare.py", "v2368_b_prospective_pair/audit.py",
        "v2357_crossing_a_paired_commitment/run.py", "v2357_crossing_a_paired_commitment/audit.py",
        "v2299_visible_crossing_reference/run.py", "v2299_visible_crossing_reference/scene.py", "v2299_visible_crossing_reference/audit.py")]
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        run_remaining(base, registered, source, states, deadline)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(states))
    summary = OUT / "SUMMARY"
    (summary / "drive").mkdir(parents=True)
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"conditions": states, "new_formal_tasks": 0}))
    appeared = [OUT / condition / "PAIR/drive/RESULT.json" for condition in ("minus4", "plus4")]
    registered.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", *source, *(path for path in appeared if path.is_file())])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
