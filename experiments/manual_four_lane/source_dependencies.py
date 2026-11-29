"""Static literal Phase path closure; never imports a selected module.

This expands conservative inputs. Unknown/computed imports remain unknown;
it is NOT a full runtime, model or scientific qualification.
"""
import ast
from collections import deque
from pathlib import Path
R=Path(__file__).resolve().parents[2]


def literal_closure(initial,*,seeds=None):
    from experiments.manual_four_lane.source_scope import stable
    names=set(initial);roots=names if seeds is None else set(seeds)
    if not roots.issubset(names):raise ValueError('DEPENDENCY_SEEDS_NOT_IN_INPUT_UNIVERSE')
    queue=deque(sorted(n for n in roots if n.endswith('.py')))
    edges=[];syntax=[];visited=set();unresolved=0
    while queue:
        name=queue.popleft()
        if name in visited:continue
        visited.add(name);p=R/name;raw=stable(p)
        if b'.py'not in raw and b'experiments/'not in raw and b'.json'not in raw:continue
        try:tree=ast.parse(raw,filename=str(p))
        except SyntaxError as e:
            syntax.append(dict(path=name,line=e.lineno,selected_for_execution=False));continue
        env={'R':R,'C':p.parent,'HERE':p.parent,'__file__':str(p)}
        def value(n,depth=0):
            if depth>16:return None
            if isinstance(n,ast.Constant)and isinstance(n.value,(str,int)):return n.value
            if isinstance(n,ast.Name):return env.get(n.id)
            if isinstance(n,ast.BinOp):
                a=value(n.left,depth+1);b=value(n.right,depth+1)
                if isinstance(n.op,ast.Div)and isinstance(a,Path)and isinstance(b,str):return a/b
                if isinstance(n.op,ast.Add)and isinstance(a,str)and isinstance(b,str):return a+b
            if isinstance(n,ast.Attribute):
                a=value(n.value,depth+1)
                if isinstance(a,Path)and n.attr=='parent':return a.parent
            if isinstance(n,ast.Subscript)and isinstance(n.value,ast.Attribute)and n.value.attr=='parents':
                a=value(n.value.value,depth+1);b=value(n.slice,depth+1)
                if isinstance(a,Path)and type(b)is int and 0<=b<5:return a.parents[b]
            if isinstance(n,ast.Call)and not n.keywords:
                if isinstance(n.func,ast.Name)and n.func.id=='Path'and len(n.args)==1:
                    a=value(n.args[0],depth+1)
                    if isinstance(a,(str,Path)):return Path(a)
                if isinstance(n.func,ast.Attribute)and not n.args and n.func.attr in {'resolve','absolute'}:
                    a=value(n.func.value,depth+1)
                    if isinstance(a,Path):return a.absolute()
            return None
        for n in tree.body:
            if isinstance(n,ast.Assign)and len(n.targets)==1 and isinstance(n.targets[0],ast.Name):
                key=n.targets[0].id
                if key not in env:
                    v=value(n.value)
                    if isinstance(v,(Path,str)):env[key]=v
        candidates=set()
        for n in ast.walk(tree):
            if isinstance(n,ast.Constant)and isinstance(n.value,str)and n.value.startswith(('experiments/','current/','runtime/')):
                candidates.add(R/n.value)
            elif isinstance(n,(ast.BinOp,ast.Call)):
                v=value(n)
                if isinstance(v,Path):candidates.add(v.absolute())
                elif isinstance(n,ast.BinOp)and isinstance(n.op,ast.Div):unresolved+=1
        for q in sorted(candidates):
            if '..'in q.parts or not q.is_relative_to(R):continue
            if not any(q.is_relative_to(R/d)for d in ['experiments','current','runtime']):continue
            if q.suffix not in {'.py','.json','.cpp','.h','.hpp','.npy','.npz'}or not q.is_file():continue
            b=stable(q)  # Reject aliases outside Phase BEFORE reading bytes.
            if q.suffix!='.py'and len(b)>2097152:continue
            target=str(q.relative_to(R))
            if target not in names:
                names.add(target);edges.append(dict(from_path=name,to_path=target))
            if q.suffix=='.py'and target not in visited:queue.append(target)
    return names,dict(scope='STATIC_LITERAL_PHASE_SOURCE_PATH_CLOSURE_ONLY',
        initial_files=len(initial),final_files=len(names),visited_python=len(visited),
        entry_and_runtime_seed_files=sorted(roots),
        added_edges=edges,uncompilable_archival_inputs=syntax,
        unresolved_path_expressions=unresolved,full_runtime_closure_qualified=False,
        numeric_imports=0,models=0,algorithm_starts=0,old_Source_once_retries=0)
