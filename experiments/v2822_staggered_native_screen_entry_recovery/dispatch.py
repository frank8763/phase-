"""Recover the unused V2821 solver calls within the original time window."""
from datetime import datetime, timezone
import importlib.util
from pathlib import Path


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP, RUNS = ROOT / "experiments", ROOT / "runs"
PRIOR = "v2821_staggered_stopped_native_screen"
OUT = RUNS / HERE.name
WAVE = "phase-v2822-staggered-native-screen-entry-recovery"
CUTOFF = datetime.fromisoformat("2026-12-07T11:54:46+08:00")


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(name or path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


original = load(EXP / PRIOR / "dispatch.py", "phase_v2822_parent_dispatch")
GRID, ROOTS, SOURCE, ZERO = original.GRID, original.ROOTS, original.SOURCE, original.ZERO


def main():
    previous = RUNS / PRIOR
    assert (previous / "QUEUE_EXIT").read_text().strip() == "0"
    assert not list(previous.rglob("PROPOSALS.json")) and not list(previous.rglob("CANDIDATES.jsonl"))
    base = load(EXP / "v2323_global_static_pair/dispatch.py")
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    verify = load(EXP / "v2783_south_rpp_terminal_bank/dispatch.py").verify_members
    record = base.record
    record.transport.api = base.transport_api
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    failure = previous / "positive/drive/FAILURE.json"
    summary = previous / "SUMMARY/drive/RESULT.json"
    source = previous / "SOURCE_READBACK.json"
    first = helper.receipt("phase-v2821-staggered-stopped-native-screen-positive")
    terminal = helper.receipt("phase-v2821-staggered-stopped-native-screen-summary")
    verify(base, indexer, token, first, [failure, source])
    verify(base, indexer, token, terminal, [summary])
    inherited = base.read(source)["files"]
    assert record.transport.sha((EXP / PRIOR / "run.py").read_bytes()) == inherited[f"experiments/{PRIOR}/run.py"]
    phases = base.read(summary)["phases"]
    assert phases["positive"]["classification"] == "technical_censor"
    assert phases["negative"]["classification"] == "unexecuted"
    assert "has no attribute 'reference'" in base.read(failure)["error"]
    evidence = [failure, summary, first, terminal, EXP / PRIOR / "run.py", EXP / PRIOR / "dispatch.py"]

    def bind_recovery(path, name=None):
        module = load(path, name)
        if path.parent.name == "v2450_a_bounded_causal_timing_transfer":
            freeze = module.git_scope

            def freeze_with_prior(base, record, sources, message, output, inherited=()):
                assert (CUTOFF - datetime.now(timezone.utc)).total_seconds() >= 2100
                return freeze(base, record, [*sources, *evidence], message, output, inherited)

            module.git_scope = freeze_with_prior
        return module

    assert (CUTOFF - datetime.now(timezone.utc)).total_seconds() >= 2300
    original.HERE, original.OUT, original.WAVE = HERE, OUT, WAVE
    original.load = bind_recovery
    original.main()


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
