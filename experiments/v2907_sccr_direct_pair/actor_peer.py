"""Bound the V2907 frozen actor process by the caller's remaining decision time."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
import math
import os
from pathlib import Path
import signal
import socket
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.v2855_confirmation_offline_runtime_adapters.budget import DecisionTimeout, STOP_TICKS
from experiments.v2907_sccr_direct_pair.actor_binding import bind_frozen_actor, hash_file, pinned_actor_imports


FRAME_LIMIT = 16 * 1024
DIMENSIONS = (107, 186)


def send(connection, message):
    data = (json.dumps(message, separators=(",", ":"), allow_nan=False) + "\n").encode()
    if len(data) > FRAME_LIMIT:
        raise ValueError("SCCR actor message exceeds its frame limit")
    connection.sendall(data)


def receive(connection, budget=None):
    data = bytearray()
    while not data.endswith(b"\n"):
        if budget is not None:
            connection.settimeout(budget.remaining())
        chunk = connection.recv(FRAME_LIMIT - len(data) + 1)
        if not chunk:
            if data:
                raise ValueError("Incomplete SCCR actor message")
            return None
        data.extend(chunk)
        if len(data) > FRAME_LIMIT:
            raise ValueError("SCCR actor message exceeds its frame limit")
    return json.loads(data)


class ActorPeer:
    def __init__(self, argv, log, episode_id):
        self.episode_id = episode_id
        self.budget = None
        self.initialized = False
        self.connection, child = socket.socketpair()
        try:
            with child:
                self.process = subprocess.Popen([*argv, str(child.fileno())], pass_fds=(child.fileno(),),
                                                stdin=subprocess.DEVNULL, stdout=log, stderr=log,
                                                start_new_session=True)
        except BaseException:
            self.connection.close()
            raise

    def _exchange(self, budget, request=None):
        if self.connection is None:
            raise ValueError("SCCR actor connection is closed")
        try:
            if request is not None:
                self.connection.settimeout(budget.remaining())
                send(self.connection, request)
            reply = receive(self.connection, budget)
            budget.remaining()
            if not isinstance(reply, dict) or reply.get("episode_id") != self.episode_id:
                raise ValueError("SCCR actor reply is missing or belongs to a different arm")
            return reply
        except (socket.timeout, DecisionTimeout) as error:
            self.close(terminate=True)
            raise DecisionTimeout("SCCR actor exceeded the shared decision deadline") from error
        except (ValueError, OSError):
            self.close(terminate=True)
            raise

    def ready(self, budget, weights):
        if self.initialized:
            raise ValueError("SCCR actor startup was already verified")
        reply = self._exchange(budget)
        if reply != {"episode_id": self.episode_id, "ready": True, "weights_sha256": weights}:
            self.close(terminate=True)
            raise ValueError("SCCR actor did not verify both frozen weight archives")
        self.initialized = True
        return reply

    @contextmanager
    def decision(self, budget):
        if not self.initialized or self.connection is None:
            raise ValueError("SCCR actor process is unavailable")
        if self.budget is not None:
            raise ValueError("Only one SCCR decision can own the actor process")
        self.budget = budget
        try:
            yield
        finally:
            self.budget = None

    def predict(self, dimension, features, receipt_id):
        import numpy as np

        if self.budget is None:
            raise ValueError("SCCR inference requires the current decision budget")
        event = {"episode_id": self.episode_id, "native_tick": int(receipt_id), "dimension": dimension}
        reply = self._exchange(self.budget, {**event, "features": features.tolist()})
        if set(reply) != set(event) | {"action"} or any(reply[key] != value for key, value in event.items()):
            self.close(terminate=True)
            raise ValueError("SCCR actor reply does not match its measured input")
        return np.asarray(reply["action"], dtype=np.float32)

    def close(self, *, terminate=False):
        if self.connection is not None:
            self.connection.close()
            self.connection = None
        if not terminate:
            try:
                self.process.wait(timeout=2.)
            except subprocess.TimeoutExpired:
                terminate = True
        if terminate and self.process.poll() is None:
            try:
                os.killpg(self.process.pid, signal.SIGKILL)
            except ProcessLookupError:
                pass
            self.process.wait(timeout=2.)


class RemoteActor:
    def __init__(self, peer, dimension):
        self.peer = peer
        self.dimension = dimension

    def predict_component(self, features, *, receipt_id):
        return self.peer.predict(self.dimension, features, receipt_id)


def serve(connection, episode_id, actors):
    """Consume only the current 107/186 policy vectors and their receipt IDs."""
    import numpy as np

    weights = {str(size): actors[size].weights_sha256 for size in DIMENSIONS}
    send(connection, {"episode_id": episode_id, "ready": True, "weights_sha256": weights})
    previous, pending = STOP_TICKS - 1, None
    while (request := receive(connection)) is not None:
        if set(request) != {"episode_id", "native_tick", "dimension", "features"} or request["episode_id"] != episode_id:
            raise ValueError("Unexpected SCCR actor input fields or arm")
        tick, size, features = (request[key] for key in ("native_tick", "dimension", "features"))
        if (type(tick) is not int or tick < STOP_TICKS or tick % 5 or tick <= previous
                or type(size) is not int or size != (107 if pending is None else 186)
                or (pending is not None and tick != pending)
                or type(features) is not list or len(features) != size
                or any(type(value) not in (int, float) or not math.isfinite(value) for value in features)):
            raise ValueError("SCCR actor input is outside the causal paired feature sequence")
        vector = np.asarray(features, dtype=np.float32)
        action = actors[size].predict_component(vector, receipt_id=str(tick))
        send(connection, {"episode_id": episode_id, "native_tick": tick, "dimension": size, "action": action.tolist()})
        if size == 107:
            pending = tick
        else:
            previous, pending = tick, None


def main():
    scope, expected_claim, forward_limit, descriptor = sys.argv[1:]
    scope = Path(scope).resolve()
    finalized = ROOT / "runs/v2905_confirmation_heldout"
    claim_path, source_path = scope / "QUEUE.once", scope / "SOURCE_READBACK.json"

    def admit():
        if (scope.parent != ROOT / "runs" or not scope.name.startswith("v2907_sccr_direct_pair_arm_")
                or os.sched_getaffinity(0) != {2} or os.environ.get("PHASE_REPO") != str(ROOT)
                or int(os.environ["PHASE_HOST_NET_INODE"]) == Path("/proc/self/ns/net").stat().st_ino
                or not (finalized / "FINAL/RESULT.json").is_file()
                or json.loads((finalized / "STATUS.json").read_bytes())["status"] != "FINAL_RESULT_READY"
                or hash_file(claim_path) != expected_claim):
            raise ValueError("SCCR actors require a registered isolated arm after the held-out closure")
        receipt = json.loads(claim_path.read_bytes())
        wall = datetime.now(timezone.utc)
        if (not receipt["assignment_id"].endswith("__SCCR-CP")
                or datetime.fromisoformat(receipt["layout_cutoff_utc"]) <= wall):
            raise ValueError("SCCR actor arm identity or deadline differs")
        return receipt

    receipt = admit()
    files = json.loads(source_path.read_bytes())["files"]
    actor = bind_frozen_actor(files, admit, forward_limit=int(forward_limit))
    with socket.socket(fileno=int(descriptor)) as connection, pinned_actor_imports(files):
        serve(connection, receipt["assignment_id"], {size: actor(size) for size in DIMENSIONS})


if __name__ == "__main__":
    main()
