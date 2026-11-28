"""Supplemental conservative literal-loader sites, not another prefix walk.

The first symbolic pass missed spec.loader and alias-producing assignments.
Follow literal Python loader targets even in deferred code, marking that fact;
no inferred runtime execution, imports or native calls are performed.
"""
import ast,hashlib
from pathlib import Path
from import_graph import Graph,Unknown

def supplement(root,first):
    root=Path(root);g=Graph(root);queue=list(first['nodes']);seen=set();nodes={};edges=[];unresolved=[];resources={}
    while queue:
        key=queue.pop(0)
        if key in seen:continue
        seen.add(key);assert len(seen)<=512,'SUPPLEMENT_512_SOURCE_FILES'
        p=g.safe(root/key);raw=p.read_bytes();t=ast.parse(raw);e={'R':root,'C':p.parent,'__file__':str(p),'__path__':p,'Path':Path}
        # Only known file/path expression assignments, never execute functions.
        for n in t.body:
            if isinstance(n,ast.Assign):
                if any(isinstance(x,ast.Call)and ast.unparse(x.func)not in {"Path","str"}and not(isinstance(x.func,ast.Attribute)and x.func.attr in {"resolve","absolute"})for x in ast.walk(n.value)):continue
                try:v=g.value(n.value,e)
                except (Unknown,TypeError,KeyError,IndexError,ValueError,AssertionError):continue
                for target in n.targets:
                    if isinstance(target,ast.Name)and isinstance(v,(str,Path,tuple,list)):e[target.id]=v
        nodes[key]=dict(bytes=len(raw),sha256=hashlib.sha256(raw).hexdigest(),possibly_deferred=True)
        for n in ast.walk(t):
            if not isinstance(n,ast.Call):continue
            name=ast.unparse(n.func);isloader=name.endswith('spec_from_file_location')or name in {'load','context.load'}
            if isloader and len(n.args)>=2:
                try:target=g.safe(g.value(n.args[1],e))
                except (Unknown,TypeError,KeyError,IndexError,ValueError,AssertionError):
                    unresolved.append(dict(owner=key,line=n.lineno,loader=name,expression=ast.unparse(n.args[1])));continue
                if target.suffix!='.py':continue
                edges.append(dict(owner=key,line=n.lineno,target=str(target.relative_to(root)),possibly_deferred=True,loader=name))
                if target.is_file():queue.append(str(target.relative_to(root)))
                else:unresolved.append(dict(owner=key,line=n.lineno,missing_target=str(target.relative_to(root))))
            elif isinstance(n.func,ast.Attribute)and n.func.attr in {'read_text','read_bytes'}:
                try:target=g.safe(g.value(n.func.value,e))
                except (Unknown,TypeError,KeyError,IndexError,ValueError,AssertionError):continue
                if target.is_relative_to(root/'experiments')and target.suffix in {'.json','.npz','.xml'}and target.is_file():
                    b=target.read_bytes();resources[str(target.relative_to(root))]=dict(bytes=len(b),sha256=hashlib.sha256(b).hexdigest(),owner=key,line=n.lineno,possibly_deferred=True)
    return dict(nodes=nodes,edges=edges,unresolved_loader_expressions=unresolved,config_resources=resources,prefix_walk_NOT_repeated=True,actual_source_execution=0,full_runtime_closure_qualified=False)
