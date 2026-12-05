"""Verify the common observation and commanded trajectory before any long intervention."""
from types import SimpleNamespace


def main(run, case):
    compare = run.load("phase_v2382_physical_compare", run.ROOT / "experiments/v2373_b_shifted_phase_execution/compare.py")
    pair = SimpleNamespace(ROOT=run.ROOT, OUT=run.OUT / case, KEY=run.KEY, ref=run.ref, online=run.online)
    checks = [run.ref.read(pair.OUT / run.KEY / arm / "drive/TRAJECTORY_AUDIT.json") for arm in run.ARMS]
    assert checks[0]["controlled_departure_native"] == checks[1]["controlled_departure_native"]
    compare.main(pair)
