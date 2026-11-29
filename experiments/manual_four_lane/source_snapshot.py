"""Hash-pinned source-index inheritance; no execution or gate authority.

Use the existing immutable snapshot as an index parent, with explicit byte
overrides. This avoids another full local index copy; actual source transport
still verifies every merged member. No log/physical recording format changes.
"""
import gzip
import hashlib
import json
from pathlib import Path

R=Path(__file__).resolve().parents[2]


def load_snapshot(path,depth=0):
    p=Path(path).absolute()
    if depth>8 or not p.is_relative_to(R/'runs')or p.is_symlink()or '..'in p.parts:
        raise ValueError('EXACT_PHASE_SOURCE_INDEX_PATH')
    raw=p.read_bytes();v=json.loads(gzip.decompress(raw))
    if 'inherit_snapshot_path'in v:
        parent=R/v['inherit_snapshot_path'];b=parent.read_bytes()
        if hashlib.sha256(b).hexdigest()!=v['inherit_snapshot_sha256']:
            raise ValueError('INHERITED_SOURCE_INDEX_BYTES_CHANGED')
        old=load_snapshot(parent,depth+1)
        v=dict(v,files=dict(old['files'],**v['files']),aliases=dict(old['aliases'],**v['aliases']))
    return v
