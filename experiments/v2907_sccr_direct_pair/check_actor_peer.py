"""Exercise the persistent data channel and timeout with software actors."""

from hashlib import sha256
import json
import os
from pathlib import Path
import socket
import subprocess
import sys
from time import sleep

import numpy as np

from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionBudget, DecisionTimeout
from experiments.v2907_sccr_direct_pair.actor_peer import ActorPeer, RemoteActor, serve


EPISODE = "software_transport_check"
WEIGHTS = {"107": "software_base", "186": "software_residual"}


class SoftwareActor:
    def __init__(self, size, slow):
        self.size = size
        self.slow = slow
        self.weights_sha256 = WEIGHTS[str(size)]

    def predict_component(self, features, *, receipt_id):
        assert features.dtype == np.float32 and features.shape == (self.size,) and receipt_id == "2200"
        if self.slow:
            sleep(2.)
        return np.asarray([self.size / 200., -.125], np.float32)


def software_peer(argument):
    return ActorPeer([sys.executable, "-B", "-m", "experiments.v2907_sccr_direct_pair.check_actor_peer", argument],
                     subprocess.DEVNULL, EPISODE)


def main():
    assert os.sched_getaffinity(0) == {0}
    peer = software_peer("quick")
    try:
        def predict(size):
            return RemoteActor(peer, size).predict_component(np.zeros(size, dtype=np.float32), receipt_id="2200")

        peer.ready(DecisionBudget(seconds=4.), WEIGHTS)
        budget = DecisionBudget(seconds=3.)
        try:
            predict(107)
        except ValueError as error:
            assert "current decision budget" in str(error)
        else:
            raise AssertionError("An unbudgeted inference was admitted")
        with peer.decision(budget):
            for size in (107, 186):
                assert np.array_equal(predict(size), np.asarray([size / 200., -.125], np.float32))
        try:
            with peer.decision(budget):
                predict(107)
        except ValueError as error:
            assert "reply is missing" in str(error)
        else:
            raise AssertionError("The actor served the same feature receipt twice")
    finally:
        peer.close()

    slow = software_peer("slow")
    try:
        slow.ready(DecisionBudget(seconds=4.), WEIGHTS)
        try:
            with slow.decision(DecisionBudget(seconds=.1)):
                RemoteActor(slow, 107).predict_component(np.zeros(107, dtype=np.float32), receipt_id="2200")
        except DecisionTimeout:
            assert slow.process.poll() is not None and slow.connection is None
        else:
            raise AssertionError("An expired policy process was left active")
    finally:
        slow.close()
    root = Path(__file__).resolve().parents[2]
    sources = [Path(__file__).resolve(), Path(__file__).resolve().with_name("actor_peer.py")]
    print(json.dumps({
        "status": "PERSISTENT_SCCR_ACTOR_TRANSPORT_VERIFIED_OFFLINE",
        "paired_feature_receipts_transmitted": [107, 186],
        "duplicate_and_unbudgeted_calls_refused": True,
        "late_software_peer_terminated": True,
        "weight_loads_and_real_policy_calls": 0,
        "vehicle_steps": 0,
        "source_sha256": {str(path.relative_to(root)): sha256(path.read_bytes()).hexdigest() for path in sources},
    }, indent=2))


if __name__ == "__main__":
    if len(sys.argv) == 3:
        argument, descriptor = sys.argv[1:]
        with socket.socket(fileno=int(descriptor)) as channel:
            serve(channel, EPISODE, {size: SoftwareActor(size, argument == "slow") for size in (107, 186)})
    else:
        main()
