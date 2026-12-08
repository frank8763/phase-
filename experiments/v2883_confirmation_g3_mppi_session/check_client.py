"""Verify persistent IPC rejects stale replies and bounds a stalled peer."""

import json
import os
import sys
import time

from client import Client
from peer import ROOT, seed_row
from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, DecisionTimeout


def command(style):
    script = """
import json, sys, time
seed = json.loads(next(sys.stdin))['seed']
print('mock startup')
print('PHASE_MPPI_SESSION ' + json.dumps({
    'status': 'ready', 'seed': {**seed, 'seeded_before_constructor': True}}), flush=True)
for line in sys.stdin:
    tick = json.loads(line)['tick']
    if sys.argv[1] == 'stall':
        time.sleep(30)
    if sys.argv[1] == 'stale':
        tick -= 5
    print('PHASE_MPPI_SESSION ' + json.dumps({'tick': tick, 'status': 0}), flush=True)
"""
    return [sys.executable, "-u", "-c", script, style]


def main():
    assert os.sched_getaffinity(0) == {6}
    out = ROOT / "runs/v2883_confirmation_g3_mppi_session"
    with (out / "MOCK_PEER.console").open("wb") as log:
        seed = seed_row("D101")
        good = Client(log, command("healthy"))
        good.start(seed, DecisionBudget(seconds=2.))
        assert [good.solve({"tick": tick}, DecisionBudget(seconds=2.))["tick"]
                for tick in (2200, 2700)] == [2200, 2700]
        good.close()
        assert good.process.returncode == 0
        for style, exception in (("stale", RuntimeError), ("stall", DecisionTimeout)):
            failed = Client(log, command(style))
            failed.start(seed, DecisionBudget(seconds=2.))
            begin = time.monotonic()
            try:
                failed.solve({"tick": 2200}, DecisionBudget(seconds=.20))
            except exception:
                assert failed.process.poll() is not None and time.monotonic() - begin < 2.
            else:
                raise AssertionError(style)
    print(json.dumps({"passed": True, "matched_replies": 2, "stale_reply_rejected": True,
                      "stalled_peer_terminated": True, "new_native_queries": 0}))


if __name__ == "__main__":
    main()
