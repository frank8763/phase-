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
        removed=v.get('retired_generated_metadata_views',[])
        roots={'manual_literal_closure_source','manual_config_generator_source','manual_startup_dataclasses_source','manual_ambient_preload_source','manual_compiler_flags_source'}
        views={'EXTERNAL_BINDING.json','GROUP_RESERVATION.json','PARENT_SOURCE_RECOVERY.json','PARENT_ACTUAL_INPUT_RECOVERY.json','STATIC_LITERAL_DEPENDENCY_CLOSURE.json.gz'}
        def retired(n):
            p=Path(n)
            limits=n.startswith('runs/manual_resource_pipe_source/qualification/')and len(p.parts)==5 and p.parts[3]in {'PSF','PCBF','SCCR'}and p.name=='LIMITS_DRAFT.json'
            artifact=n.startswith('runs/manual_resource_pipe_source/methods/')and len(p.parts)==5 and p.parts[3]in {'PSF','PCBF','SCCR'}and p.name in {'DERIVED_CODE_RECIPES.json','MANUAL_BODY_BINDING.json','NATIVE_CALLBACK_ELF_BINDING.json'}
            return n in {'runs/manual_resource_pipe_source/PARENT_INITIALIZER_GROUP_ONCE.json','runs/manual_constructor_geometry_source/PARENT_SOURCE_RECOVERY.json'} or artifact or limits or(n.startswith('runs/manual_literal_closure_source/')and n.endswith('.json'))or(len(p.parts)==3 and p.parts[0]=='runs'and p.parts[1]in roots and p.name in views)
        if len(removed)!=len(set(removed))or not all(retired(n)for n in removed):
            raise ValueError('ONLY_EXPLICIT_RETIRED_GENERATED_METADATA_VIEWS')
        if any(n not in old['aliases']for n in removed):
            raise ValueError('ONLY_GENERATED_ALIAS_VIEWS_CAN_BE_RETIRED')
        files={n:h for n,h in old['files'].items()if n not in removed}
        aliases={n:h for n,h in old['aliases'].items()if n not in removed}
        v=dict(v,files=dict(files,**v['files']),aliases=dict(aliases,**v['aliases']))
    return v
