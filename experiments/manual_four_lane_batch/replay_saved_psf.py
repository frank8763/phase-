"""Replay only the sealed PSF formal prefix, in a new isolated output scope."""

import hashlib
import json
import os
from pathlib import Path
import sys
import time
from types import SimpleNamespace


ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT/'runs/manual_four_lane_production_wire'
ACTUAL = SOURCE/'assignments/PSF/common_01/actual'
CLOSE = ROOT/'runs/manual_psf_common01_formal_result_sync/REMOTE_CLOSURE.json'
OUTPUT = ROOT/'runs/manual_four_lane_batch_validation/replay_verified_inputs'
sys.path.insert(0, str(ROOT))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    if path.is_symlink() or not path.is_file() or path.resolve() != path:
        raise ValueError('REPLAY_EXPECTED_LOCAL_REGULAR_INPUT')
    return json.loads(path.read_bytes())


def run():
    from experiments.v2333_manual_four_cpu.resource_policy import install
    from experiments.v2334_four_lane_io.entry_support import receive, verify
    from experiments.manual_four_lane.source_snapshot import load_snapshot
    from experiments.manual_four_lane.packed_auditor_source import verify_produced_fields
    from experiments.manual_four_lane.record_block_reader import Reader

    install('PSF')
    locks, identity = receive('PSF')
    try:
        own_deadline = min(float(sys.argv[1]), time.time() + 55)
        assert time.time() + 5 < own_deadline <= 1796032800
        closure = read(CLOSE)
        completion = read(ACTUAL.parent/'COMPLETION.json')
        assert closure['release'] == 463027923 and closure['actual_all_block_member_whole_index_sha']
        assert completion['closed'] and completion['formal_assignment']
        result = read(ACTUAL/'RESULT.json')
        assert completion['result_sha256'] == sha(ACTUAL/'RESULT.json')
        assert result['evidence_saved'] and result['canonical_nplus1_complete']
        core = read(SOURCE/'SOURCE_FREEZE.json')
        snapshot = SOURCE/'FROZEN_SOURCE_INPUTS.json.gz'
        assert core['snapshot_sha256'] == sha(snapshot)
        assert sha(SOURCE/'SOURCE_FREEZE.json') == read(ACTUAL.parent/'PILOT_ADMISSION.json')['source_freeze_sha256']
        frozen = load_snapshot(snapshot)
        files = frozen['files']
        native_sources = (
            'experiments/v882_runtime_evidence_repair/physical.py',
            'experiments/v855_renewal_worker/dynamic_contact.py',
            'experiments/v855_renewal_worker/dynamic_scene.py',
            'runtime/mk-mini/experiments/phase_rpccr_p0b76_online_gate_v1/contact_contract.py',
        )
        for name in native_sources:
            assert sha(ROOT/name) == files[name], name

        import mujoco as mj
        import numpy as np
        external_path = SOURCE/'EXTERNAL_BINDING.json'
        external_name = str(external_path.relative_to(ROOT))
        target = external_path.resolve()
        row = frozen['aliases'][external_name]
        assert target.is_relative_to(ROOT) and os.readlink(external_path) == row['link']
        assert str(target.relative_to(ROOT)) == row['target']
        assert sha(target) == row['sha256'] == files[external_name]
        external = read(target)
        package_paths = {Path(module.__file__).resolve().parent for module in (mj, np)}
        for row in external['package_roots']:
            folder = Path(row['root'])
            if folder in package_paths:
                package_rows = [(str(path.relative_to(folder)), path.stat().st_size, sha(path))
                                for path in sorted(folder.rglob('*')) if path.is_file() and not path.is_symlink()]
                assert hashlib.sha256(json.dumps(package_rows, separators=(',', ':')).encode()).hexdigest() == row['tree_sha256']
                package_paths.remove(folder)
        assert not package_paths
        from experiments.v882_runtime_evidence_repair.physical import replay
        sys.path[:0] = [str(ROOT/'experiments'/name) for name in
                        ('v855_renewal_worker', 'v858_nav2_verified', 'v856_nav2_foundation')]
        sys.path.insert(3, str((ROOT/native_sources[-1]).parent))
        from dynamic_contact import GeometryCatalog
        from dynamic_scene import Motion
        import contact_contract
        assert Path(contact_contract.__file__).resolve() == ROOT/native_sources[-1]

        setup = read(ACTUAL/'physics/SETUP.json')
        model = ACTUAL/'physics/scene_model.mjb'
        assert sha(model) == setup['model_sha256'] == result['scene_contract']['model_sha256']
        packed = result['physical']['packed_physical']
        records = Reader(ACTUAL/'PHYSICAL_RECORDS.blocks', packed)
        rows = records.replay_rows(np)
        total = len(rows)
        assert total == result['new_actual_native'] == 1035
        if sys.argv[2:] == ['--preflight']:
            return dict(scope='SAVED_REPLAY_IMPORT_AND_INPUT_PREFLIGHT', raw_rows=total, model_native=0,
                        original_contact_and_motion_loaded=True, runtime_packages_checked=True)
        assert not sys.argv[2:]
        m = mj.MjModel.from_binary_path(str(model))
        mode = mj.mjtState.mjSTATE_INTEGRATION
        with np.load(ACTUAL/'physics/INITIAL_STATE.npz', allow_pickle=False) as saved:
            initial = saved['state'].copy()
        assert len(initial) == mj.mj_stateSize(m, mode)
        d = mj.MjData(m)
        mj.mj_setState(m, d, initial, mode)
        mj.mj_forward(m, d)
        for key in ('qpos', 'qvel', 'ctrl', 'mocap_pos', 'mocap_quat', 'time'):
            assert np.asarray(getattr(d, key)).tobytes() == next(records.state_fields(key, full=True)), key
        contacts = [list(map(tuple, frame)) for frame in records.contacts]
        catalog = GeometryCatalog(m, mj, ACTUAL/'physics/PATCHED_ASSEMBLY.xml')
        actor = Motion(setup['actor'])
        def native(model, data):
            verify(locks)
            mj.mj_step(model, data)
        vehicle = SimpleNamespace(m=m, initial=initial, spec=mode, rows=rows,
                                  contacts=contacts, catalog=catalog, actor=actor, native=native)
        outcome = replay(vehicle, own_deadline, OUTPUT)
        byte_proof = (verify_produced_fields(SimpleNamespace(index=records), packed, actual_native=total,
                                             own_replay_native=outcome['replay_native'])
                      if outcome['passed'] else None)
        return dict(scope='PSF_SEALED_FORMAL_PREFIX_OFFLINE_REPLAY', **outcome,
                    original_recorded_replay_native=completion['replay_native'],
                    recorded_result_sha256=completion['result_sha256'],
                    model_sha256=setup['model_sha256'], namespace=identity,
                    independent_physical_byte_proof=byte_proof,
                    complete_formal_independent_scientific_audit=False,
                    newly_generated_control_steps=0)
    finally:
        for fd in locks:
            os.close(fd)


if __name__ == '__main__':
    print(json.dumps(run(), sort_keys=True))
