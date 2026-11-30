"""Exercise the real SCCR import and first proposal with a read-only code checker."""
import builtins
import gzip
import hashlib
import json
import os
from pathlib import Path
import sys
import types

import numpy  # Preload the bound numerical runtime before checking Phase code.

from experiments.manual_four_lane_batch.sccr_controller_binding import RECIPES, verify_caller
from experiments.v2264_derived_runtime_code_binding.code_identity import code_sha

R = Path(__file__).resolve().parents[2]
SOURCE = R/'runs/manual_dec01_sccr'
SAVED = R/'runs/v2170_sccr_live_source_scope/components/SCCR/actual/SCCR_UNION_000000.json'
ENTRY = R/'experiments/v2176_sccr_common_plant_component/cp_controller.py'


def proposal(module):
    frame = json.loads(SAVED.read_bytes())
    controller = module.Controller('software_saved_origin')
    initial = controller.previous_action()
    packet = frame['sensor_packet']
    packet['producer_proof'].update(episode_id=initial['episode_id'], previous_action_commit=initial['commit'])
    assert packet['previous_body_command'] == initial['virtual_action']
    frame['sensor_packet_sha256'] = module._impl.digest(packet)
    return initial, controller.propose(frame, episode_id=initial['episode_id'])


def run():
    assert os.sched_getaffinity(0) == {2}
    sys.path[:0] = [str(R/'experiments/manual_four_lane'), str(R/'experiments/v2271_joined_initializer_recording_driver')]
    import context
    from experiments.manual_four_lane.owner_guard import build
    # No scientific admission callback, model, or physical owner is installed.
    original = proposal(context.load('software_reference_controller', ENTRY))
    context.SOURCE = SOURCE
    context.CAPTURE_LAYOUT = 'PHREC1_BATCH'
    snap = json.loads(gzip.decompress((SOURCE/'FROZEN_SOURCE_INPUTS.json.gz').read_bytes()))
    files = dict(snap['files'])
    for path in ('experiments/manual_four_lane/owner_guard.py',
                 'experiments/manual_four_lane_batch/sccr_controller_binding.py'):
        files[path] = hashlib.sha256((R/path).read_bytes()).hexdigest()
    context.METHOD_SOURCE = R/snap['method_binding_roots']['SCCR']
    guard = build(context, files)
    fragments = {}
    original_exec = builtins.exec

    def checked(value, globals=None, locals=None):
        frame = sys._getframe(1)
        if not isinstance(value, types.CodeType):
            raise ValueError('SOFTWARE_SCOPE_UNCOMPILED_CODE')
        name = Path(value.co_filename)
        if value.co_filename.startswith('<') or name.is_relative_to(R):
            receipt = guard.check_code(value)
            if value.co_filename.startswith('<'):
                row = guard.derived[receipt['code_sha256']]
                verify_caller(row, frame.f_code)
                fragments[value.co_filename] = (value, row)
        if globals is None:
            globals = frame.f_globals
            if locals is None:
                locals = frame.f_locals
        return original_exec(value, globals, locals)

    context.ACTIVE_EXEC_GUARD = guard
    builtins.exec = checked
    try:
        actual = proposal(context.load('software_checked_controller', ENTRY))
    finally:
        builtins.exec = original_exec
        context.ACTIVE_EXEC_GUARD = None
    assert set(fragments) == {row[2] for row in RECIPES}
    assert actual == original
    for code, row in fragments.values():
        try:
            guard.check_code(code.replace(co_filename='<substituted>'))
        except (AssertionError, ValueError):
            pass
        else:
            raise AssertionError('ALTERED_FRAGMENT_ACCEPTED')
        try:
            verify_caller(row, run.__code__)
        except ValueError:
            pass
        else:
            raise AssertionError('FOREIGN_CALLER_ACCEPTED')
    assert not {'mujoco','torch','jax'}.intersection(sys.modules)
    return dict(fragments={name:code_sha(code) for name,(code,_) in fragments.items()},
                saved_frame_sha256=hashlib.sha256(SAVED.read_bytes()).hexdigest(),
                identical_initial_state_and_entire_proposal=True, request=actual[1]['request'],
                negative_cases=4, physical_steps=0, actor_calls=0)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
