"""Pair the audited recovered −4 s short trace with the unused long arm."""
import fcntl
import importlib.util


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main(pair):
    if pair.OUT.name == "plus4":
        original = load(pair.ROOT / "experiments/v2373_b_shifted_phase_execution/compare.py")
        original.main(pair)
        return
    read = pair.ref.read
    old = pair.ROOT / "runs/v2373_b_shifted_phase_execution/minus4" / pair.KEY / "SHORT/drive"
    long = pair.OUT / pair.KEY / "LONG/drive"
    recovery = read(pair.OUT.parent / "RECOVERY/drive/RESULT.json")
    assert recovery["passed"] and recovery["original_technical_censor_preserved"]
    for scope in (old, long):
        for name in ("REPLAY", "INDEPENDENT_AUDIT"):
            assert read(scope / f"{name}.json")["passed"]
    assert read(long / "TRAJECTORY_AUDIT.json")["passed"]
    cert = long / "LONG_CERTIFICATE.json"
    trigger = read(cert)["native_tick"] if cert.is_file() else None
    evidence = load(pair.ROOT / "experiments/v2372_b_allocator_exact_audit/audit.py")
    with (pair.ROOT / "runs/v1643_formal_parent_metadata/OWNER.lock").open("rb") as owner, (
        pair.ROOT / "runs/v648_static_unknown/execution.lock"
    ).open("rb") as plant:
        for lock in (owner, plant):
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        prefix = evidence.compare_traces(old, long, read, trigger)
    pair.online.branch.write(pair.OUT / "PAIR/drive/RESULT.json", {"passed": True, "paired_prefix": prefix,
        "causal_trigger_native": trigger, "arms": {"SHORT": recovery["recorded_short_endpoint"], "LONG": read(long / "RESULT.json")},
        "original_short_technical_censor_preserved": True, "new_formal_tasks": 0})
