"""Qualify, execute and close the single held-out B fixed-duration arm."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2435_b_heldout_fixed_ablation"
SCREEN = RUNS / "v2434_b_factorial_certificate"
PARENT = RUNS / "v2407_joint_crossing_pairs"
WAVE = "phase-v2435-b-heldout-fixed-ablation"
CASE = "minus30"
KEY = "visible_crossing_B"
ARM = "DENSE-FIXED"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def bind(base, helper, binding, checker, case):
    screen_receipt = helper.receipt("phase-v2434-b-factorial-certificate-readout")
    source = SCREEN / "SOURCE_READBACK.json"
    result = SCREEN / "drive/RESULT.json"
    for path in (source, result):
        binding.bound_git(base, path, screen_receipt)
    frozen = dict(base.read(source)["files"])
    for path, digest in frozen.items():
        assert binding.digest(base.record, ROOT / path) == digest, path
    cases = {row["case"]: row["first_admitted"] for row in base.read(result)["cases"]}
    actual = cases[CASE]
    assert actual["broad_goal_aware"] is None and actual["broad_fixed"] is None
    assert actual["dense_fixed"][0] == actual["dense_goal_aware"][0]
    assert actual["dense_fixed"][1] == 2100 < actual["dense_goal_aware"][1]
    assert cases["plus30"]["dense_fixed"] == cases["plus30"]["dense_goal_aware"]
    record = base.record
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    artifacts = [screen_receipt, source, result]
    prior = PARENT / CASE
    for arm in ("long", "dense"):
        root = prior / KEY / arm.upper() / "drive"
        receipt = helper.receipt(f"phase-v2407-joint-crossing-pairs-{CASE}-{arm}")
        indexed = checker.indexed_members(base, receipt, token)
        for name in ("INITIAL_STATE.npz", "NATIVE_TRACE.npz", "CONTACTS.json.gz",
                     "SENSORS.json.gz", "SETUP.json", "BODY_COMMANDS.json"):
            path = root / "vehicle" / name
            relative = str(path.relative_to(ROOT))
            digest = binding.digest(record, path)
            assert indexed[relative] == digest
            assert frozen.setdefault(relative, digest) == digest
        closure = root / "RESULT.json"
        binding.bound_git(base, closure, receipt)
        artifacts.extend((receipt, closure))
    for name in ("CANDIDATE_TASKS.json", "ACTUAL_REFERENCE_INPUTS.json"):
        path = prior / name
        assert frozen[str(path.relative_to(ROOT))] == binding.digest(record, path)
        record.save(case / name, path.read_bytes())
    anchor = case / "ACTUAL_REFERENCE_INPUTS.json"
    for relative, digest in base.read(anchor).items():
        assert binding.digest(record, ROOT / relative) == digest, relative
        assert frozen.setdefault(relative, digest) == digest
    return frozen, [*artifacts, case / "CANDIDATE_TASKS.json", anchor]


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    close = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    close.verify_closed(SCREEN)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    binding = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    checker = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    record = base.record
    record.transport.api = base.transport_api
    case = OUT / CASE
    once = OUT / "QUEUE.once"
    with once.open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat()+"\n")
    inherited, artifacts = bind(base, helper, binding, checker, case)
    source = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py", "audit.py")]
    source.extend(EXP / name for name in (
        "v2399_fixed_duration_ablation/run.py", "v2382_shifted_crossing_pairs/audit.py",
        "v2352_online_entry_trace_validation/screen.py", "v2372_b_allocator_exact_audit/audit.py"))
    source.extend(artifacts)
    proof = case / "SOURCE_READBACK.json"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(source, "Freeze the one held-out B fixed-duration physical ablation")
        anchored = record.readback(source)
        for path, digest in anchored["files"].items():
            assert inherited.setdefault(path, digest) == digest, path
        record.save(proof, record.transport.encoded({"commit": anchored["commit"], "files": inherited}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)

    try:
        log = helper.invoke(base, CASE, "preflight", 120)
        rehearsal = case / "FIXED_REHEARSAL_RESULT.json"
        preflight = case / "PREFLIGHT.json"
        admission = case / "ADMISSION_READBACK.json"
        inputs = [proof, log, once, OUT / "OWNED_CHILD"]
        entry = case / "ENTRY"
        (entry / "drive").mkdir(parents=True)
        qualified = rehearsal.is_file() and preflight.is_file() and all(base.read(file)["passed"] for file in (rehearsal, preflight))
        files = [path for path in (preflight, rehearsal) if path.is_file()]
        record.save(entry / "drive/RESULT.json", record.transport.encoded(
            {"passed": qualified, "new_physical_steps": 0, "method": ARM}))
        entry_receipt = helper.publish(base, "qualification", entry, [*files, *inputs])
        if not qualified:
            return False
        published = base.read(entry_receipt)
        for file in files:
            binding.bound_git(base, file, entry_receipt)
        stable = [*files, proof, once]
        record.save(admission, record.transport.encoded(
            {"commit": published["git_readback"]["commit"],
             "files": {str(file.relative_to(ROOT)): published["git_readback"]["files"][str(file.relative_to(ROOT))]
                       for file in stable}}))

        console = helper.invoke(base, CASE, ARM, 720)
        actual = case / KEY / ARM
        drive = actual / "drive"
        result = drive / "RESULT.json"
        registers = [drive / name for name in ("BOOTSTRAP.jsonl", "SOURCE_MANIFEST.json")]
        extras = [register for register in registers if register.is_file()]
        archive = helper.publish(base, "physical", actual,
                                 [*extras, admission, entry_receipt, console, OUT / "OWNED_CHILD"])
        if not result.is_file():
            return False
        binding.bound_git(base, result, archive)
        console = helper.invoke(base, CASE, "compare", 90)
        summary = OUT / "PAIR"
        payload = [archive, result, *artifacts, console, OUT / "OWNED_CHILD"]
        helper.publish(base, "comparison", summary, payload)
        return (summary / "drive/RESULT.json").is_file()
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)


if __name__ == "__main__":
    try:
        passed = main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n" if passed else "1\n")
