"""Publish only the bounded preparation audit and original V2850 registration."""
import importlib.util
import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'runs/v2851_confirmation_preparation_audit'
HERE = Path(__file__).resolve().parent
TAG = 'phase-v2851-confirmation-preparation-closure2-20261207'


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def main():
    assert os.sched_getaffinity(0) == {5}
    base = load(ROOT / 'experiments/v2323_global_static_pair/dispatch.py')
    record = base.record
    record.transport.api = base.transport_api
    load(ROOT / 'experiments/v2833_staggered_terminal_unused_screen/git_transport.py').read_small_assets(record)
    load(ROOT / 'experiments/v2727_new_layout_native_qualification/transport_recovery.py').retry_asset_upload(record)
    reg = ROOT / 'experiments/v2850_independent_confirmation_registration'
    manifest = json.loads((reg / 'FREEZE_MANIFEST.json').read_text())
    for name, digest in manifest['files'].items():
        assert record.transport.sha((ROOT / name).read_bytes()) == digest, name
    assert not (ROOT / 'runs/v2850_confirmation_registration/QUEUE.once').exists()
    files = [p for p in reg.iterdir() if p.is_file()]
    files += [p for p in HERE.iterdir() if p.is_file()]
    files += [p for p in OUT.rglob('*') if p.is_file()]
    files += [ROOT / 'docs/paper_ras/working_20261126/CONFIRMATION_GATE_REVIEW_20261207.md']
    files += [ROOT / 'RESEARCH_STATUS.md', ROOT / 'docs/PHASE_20261205_OVERNIGHT.md']
    files += [ROOT / 'runs/v2850_confirmation_registration/CHECKPOINT.json']
    assert sum(p.stat().st_size for p in set(files)) < 16 * 1024**2
    with base.locks():
        assert not record.transport.run(['git', 'diff', '--cached', '--name-only']).stdout
        head = record.transport.run(['git', 'rev-parse', 'HEAD']).stdout.decode().strip()
        remote = record.transport.run(['git', 'ls-remote', 'origin', record.REF], timeout=25).stdout.decode().split()
        assert remote == ['3acd29fc68d6fb981b7c9783e8577efc4aa735ef', record.REF]
        record.transport.run(['git', 'merge-base', '--is-ancestor', remote[0], head])
        record.transport.run(['git', 'push', 'origin', head + ':' + record.REF], timeout=60)
        assert record.transport.run(['git', 'ls-remote', 'origin', record.REF], timeout=25).stdout.decode().split() == [head, record.REF]
        assert not (ROOT / 'runs' / (TAG + '-transport')).exists()
        record.archive(OUT, TAG, extra=files)
        closure = base.read(ROOT / 'runs' / (TAG + '-transport') / 'REMOTE_CLOSURE.json')
        assert closure['verified_members'] == len(set(files))
        assert all(closure['git_readback']['files'][str(p.relative_to(ROOT))] == record.transport.sha(p.read_bytes()) for p in set(files))
        print(json.dumps({'commit': head, 'release_id': closure['release_id'], 'verified_members': closure['verified_members']}))


if __name__ == '__main__':
    main()
