"""Text/AST-only conservative graph; never import a repository module."""
import ast
import hashlib
import json
from pathlib import Path

R=Path(__file__).resolve().parents[2]
P=R/'runs/v2152_weekend_research_program'

def digest(p):
    return hashlib.sha256(p.read_bytes()).hexdigest()

def frozen():
    files={};seen=set()
    def visit(p):
        p=p.resolve();assert p.is_relative_to(R)and p not in seen and len(seen)<64
        seen.add(p);v=json.loads(p.read_text());assert p.stat().st_size<=4*1024**2
        if 'inherit_freeze_path'in v:
            parent=R/v['inherit_freeze_path'];assert digest(parent)==v['inherit_freeze_sha256'];visit(parent)
        assert all(n not in files or files[n]==h for n,h in v['files'].items())
        files.update(v['files'])
    visit(R/'runs/v2185_raw_command_original_response/SOURCE_FREEZE.json')
    return files

def inspect():
    pins=frozen();pending=[R/'experiments/v1160_safe_terminal_connection/search.py',R/'experiments/v1922_dwa_five_admission_checked/response.py'];seen={};size=0
    while pending:
        p=pending.pop(0).resolve()
        if p in seen:continue
        assert p.is_relative_to(R)and p.is_file()and not p.is_symlink()
        raw=p.read_bytes();size+=len(raw);assert size<=8*1024**2 and len(seen)<256
        tree=ast.parse(raw,filename=str(p));dirs={p.parent};explicit={};imports=[];calls=[]
        # Only unambiguous path literals. Never evaluate an expression or import.
        for n in ast.walk(tree):
            if isinstance(n,ast.Constant)and isinstance(n.value,str):
                s=n.value
                if '\n'in s or len(s)>300:continue
                if s.startswith(('experiments/','runtime/','runs/')):
                    q=R/s
                    if q.is_dir():dirs.add(q)
                    elif q.is_file()and q.suffix=='.py':explicit[q.resolve()]=n.lineno
                elif s.endswith('.py')and '/'not in s and (p.parent/s).is_file():explicit[(p.parent/s).resolve()]=n.lineno
            if isinstance(n,ast.Import):imports.extend((a.name,n.lineno)for a in n.names)
            elif isinstance(n,ast.ImportFrom):imports.append((n.module or '',n.lineno))
        for n in tree.body:
            if isinstance(n,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef)):continue
            for call in ast.walk(n):
                if isinstance(call,ast.Call):calls.append(dict(line=call.lineno,expression=ast.unparse(call.func)))
        edges=[dict(path=str(q.relative_to(R)),line=line,kind='explicit_path_literal')for q,line in sorted(explicit.items())]
        unresolved=[];ambiguous=[]
        for name,line in imports:
            if not name:unresolved.append(dict(name=name,line=line,kind='relative_import'));continue
            local=[(d/('/'.join(name.split('.'))+'.py')).resolve()for d in sorted(dirs)if(d/('/'.join(name.split('.'))+'.py')).is_file()]
            if len(local)>1:ambiguous.append(dict(name=name,line=line,candidates=[str(q.relative_to(R))for q in local]))
            if local:
                edges.extend(dict(path=str(q.relative_to(R)),line=line,kind='candidate_import_not_runtime_resolution')for q in local)
            else:unresolved.append(dict(name=name,line=line,kind='external_or_inherited_search_path_unresolved'))
        name=str(p.relative_to(R));h=hashlib.sha256(raw).hexdigest()
        seen[p]=dict(path=name,sha256=h,pinned=pins.get(name)==h,missing_pin=name not in pins,edges=edges,ambiguous=ambiguous,unresolved=unresolved,top_level_call_witnesses=calls[:24],call_witnesses_truncated=len(calls)>24)
        pending.extend(R/e['path']for e in edges)
    rows=list(seen.values())
    return dict(scope='STATIC_CONSERVATIVE_LITERAL_IMPORT_GRAPH_NOT_RUNTIME_CLOSURE',source_files=len(rows),source_bytes=size,rows=rows,missing_pins=[r['path']for r in rows if r['missing_pin']],mismatched_pins=[r['path']for r in rows if not r['pinned']and not r['missing_pin']],complete_runtime_closure_proven=False,repository_imports_model_Source_physics_replay=0,closed_V2185_unchanged=True)

if __name__=='__main__':
    full=inspect();encoded=json.dumps(full,sort_keys=True,separators=(',',':')).encode()
    # Bounded diagnostic projection, not a saved complete graph/proof.
    v={k:x for k,x in full.items()if k!='rows'}
    v.update(detailed_graph_bytes=len(encoded),detailed_graph_sha256=hashlib.sha256(encoded).hexdigest(),detailed_graph_saved=False,
             nodes=[dict(path=r['path'],sha256=r['sha256'],pinned=r['pinned'],edges=len(r['edges']),ambiguous=len(r['ambiguous']),unresolved=len(r['unresolved']))for r in full['rows']],
             preparation_failure_preserved='First detailed graph serialization exceeded64KiB before writing any result; apport secondary error arose because the diagnostic filename inspect.py shadowed stdlib inspect. Renamed inventory.py; only compact diagnostic projection saved, no larger quota or runtime qualification.')
    raw=json.dumps(v,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=64*1024
    # Existing-parent32KiB allocation, including directory margin and precharge.
    assert ((len(raw)+4095)//4096)*4096+8192<=32768,'PRECHARGED_STATIC_RESULT_LIMIT'
    out=P/'STATIC_ANALYTIC_CLOSURE_V2186.json'
    with out.open('xb')as f:f.write(raw)
    print(json.dumps({k:v[k]for k in ['scope','source_files','source_bytes','missing_pins','mismatched_pins','complete_runtime_closure_proven']}))
