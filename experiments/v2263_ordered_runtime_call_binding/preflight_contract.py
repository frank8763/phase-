"""Fail closed on the complete declared import-plan subset, before import.

This does NOT admit Source or claim model/error/ELF/replay closure. It reports
ALL missing/changed declared rows at once, preventing one-file query retries.
"""
import hashlib
from pathlib import Path

def requirements(report):
    assert report['walk_completed']and report['full_runtime_closure_qualified']is False
    rows={**report['nodes'],**report['config_resources']}
    return {name:v['sha256']for name,v in rows.items()}
def source_delta(source,report):
    required=requirements(report)
    missing={n:h for n,h in required.items()if n not in source}
    changed={n:dict(required=h,inherited=source[n])for n,h in required.items()if n in source and source[n]!=h}
    return dict(declared_required_subset=len(required),missing=missing,changed=changed,subset_manifest_covered=not missing and not changed,
                full_runtime_closure_qualified=False,scientific_Source_admitted=False)
def require_subset(root,source,report):
    delta=source_delta(source,report)
    assert delta['subset_manifest_covered'],'COMPLETE_DECLARED_SUBSET_MISSING_OR_CHANGED:'+str(delta)
    root=Path(root).absolute()
    for name,h in requirements(report).items():
        p=root/name;assert p.is_relative_to(root)
        for q in [p,*p.parents]:
            if q==root.parent:break
            assert not q.is_symlink(),'SUBSET_SOURCE_SYMLINK'
        assert p.is_file()and hashlib.sha256(p.read_bytes()).hexdigest()==h,'SUBSET_ACTUAL_BYTES_CHANGED:'+name
    return delta

def validate_cached(root,source,expected,modules):
    root=Path(root).absolute();checked=[]
    for name,path in expected.items():
        if name not in modules:continue
        module=modules[name];actual=getattr(module,'__file__',None)
        assert actual is not None and Path(actual).absolute()==root/path,'CACHED_ALIAS_PATH_MISMATCH:'+name
        p=Path(actual);assert not p.is_symlink()and path in source
        assert hashlib.sha256(p.read_bytes()).hexdigest()==source[path],'CACHED_ALIAS_SOURCE_SHA_MISMATCH:'+name
        checked.append(name)
    return checked
