"""Select the existing persistent, read-only peer and lossless console for PRIEST."""

from hashlib import sha256
from pathlib import Path
import os
import types

from experiments.manual_four_lane import peer
from experiments.manual_four_lane.client_source import replace
from experiments.manual_four_lane_batch.console_budget import Journal
from experiments.manual_four_lane_batch.console_source import client_body
from experiments.manual_four_lane_batch.large_console import QuotaFile
from experiments.v2334_four_lane_io.entry_support import verify


HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
FILENAME = str(Path(__file__).resolve()) + ':client'
SCOPE = 'PRIEST_ADAPTED_FORMAL_OPTIMIZER_ONLY'
REPLY_BYTES = 64 * 1024


def projection_input_receipt(value):
    from experiments.manual_four_lane.priest_projection import digest

    if set(value) != {'request','author','initial','maximum_calls','physical_authority'}:
        raise ValueError('PRIEST_PROJECTION_INPUT_RECORD_SCHEMA')
    return dict(sha256=digest(value), initial=value['initial'], maximum_calls=value['maximum_calls'],
                physical_authority=value['physical_authority'])


def selected_port(source):
    from experiments.v1487_priest_optimizer_contract.cpu_source import prepare_cpu_source

    relative = 'experiments/v1487_priest_optimizer_contract/cpu_source.py'
    if sha256((REPO/relative).read_bytes()).hexdigest() != source[relative]:
        raise ValueError('PRIEST_FORMAL_CPU_PORT_SOURCE')
    port = prepare_cpu_source()
    if sha256(port['source'].encode()).hexdigest() != port['ported_sha256']:
        raise ValueError('PRIEST_FORMAL_CPU_PORT_BYTES')
    return {k: port[k] for k in ('author_sha256', 'ported_sha256')}


def cpu():
    import context

    if context.METHOD != 'PRIEST' or os.sched_getaffinity(0) != {3}:
        raise ValueError('PRIEST_FORMAL_PEER_CPU3')
    return 3


def owner_environment(context):
    cpu()
    task = context.read(context.O/'PILOT_TASK.json')
    from experiments.manual_four_lane.assembly import require_owner

    guard = context.ACTIVE_EXEC_GUARD
    if guard is None:
        raise ValueError('PRIEST_FORMAL_ACTIVE_OWNER_REQUIRED')
    require_owner(task, guard.source)
    verify(context.GLOBAL_LOCK_FDS)
    for path in (Path(__file__).resolve(), HERE/'priest_worker.py'):
        guard.pinned(path)
    names = ('PILOT_TASK.json', 'PILOT_ADMISSION.json', 'PILOT_WINDOW.json', 'PILOT_ONCE_CLAIM.json')
    return dict(os.environ, PHASE_OWNER_PEER_DIGEST=context.digest(
        {name:context.sha(context.O/name) for name in names}), PHASE_FILTER_METHOD='PRIEST',
        JAX_PLATFORMS='cpu', JAX_ENABLE_X64='1', JAX_ENABLE_COMPILATION_CACHE='false')


def command(namespace, output):
    class Selected:
        def command(self, entry, target):
            if entry != REPO/'experiments/manual_four_lane/worker.py':
                raise ValueError('PRIEST_FORMAL_PEER_ENTRY_SEAM')
            return namespace.command(HERE/'priest_worker.py', target)

    return peer.command(Selected(), output)


drain = peer.drain


def body():
    raw = client_body()
    raw = replace(raw, b'from experiments.manual_four_lane import peer as peer',
                  b'from experiments.manual_dec01_remaining import priest_transport as peer')
    if raw.count(b"frame['current']") != 3:
        raise ValueError('PRIEST_FORMAL_EXACT_CLIENT_FRAME_SEAMS')
    raw = raw.replace(b"frame['current']", b"frame['frame']['current']")
    raw = replace(raw, b"scope='FILTER_OPTIMIZER_ONLY'", b'scope=peer.SCOPE')
    compile(raw, FILENAME, 'exec', dont_inherit=True)
    return raw


class PriestClient:
    def __init__(self, quota, output):
        self.quota, self.output = quota, Path(output)
        self.used = False

    def __call__(self, save, message):
        if self.used:
            raise ValueError('PRIEST_ONE_PERSISTENT_PEER_PER_ASSIGNMENT')
        self.used = True
        stream = QuotaFile(self.quota, self.output/'FILTER_NATIVE_CONSOLE.phlog')
        try:
            journal = Journal(stream, sync=stream.sync, stored_cap=stream.file_cap)
            module = types.ModuleType('phase_adapted_priest_peer_client')
            module.__file__ = FILENAME
            exec(compile(body(), FILENAME, 'exec', dont_inherit=True), vars(module))
            client = module.Client(save, message, console=journal)
        except BaseException:
            stream.close()
            raise

        class Owned:
            query = client.query

            def close(self):
                try:
                    client.close()
                finally:
                    stream.close()

        return Owned()
