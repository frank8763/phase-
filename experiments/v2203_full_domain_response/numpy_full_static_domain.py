"""Full installed NumPy file identities and declared ELF static closure, no loads."""
import datetime
import hashlib
import json
import os
import re
import signal
import subprocess
import time
from pathlib import Path
from budget import R,S

P=R/'runs/v2152_weekend_research_program'

def sha(path):
    h=hashlib.sha256()
    with path.open('rb')as f:
        for b in iter(lambda:f.read(1048576),b''):h.update(b)
    return h.hexdigest()

def elf(path):
    with path.open('rb')as f:return f.read(4)==b'\x7fELF'

def main():
    assert os.sched_getaffinity(0)=={5}and not S.exists()
    signal.signal(signal.SIGALRM,lambda *_:(_ for _ in ()).throw(TimeoutError('NUMPY_STATIC120S')));signal.alarm(120)
    begin=time.monotonic();snap_path=P/'NUMPY_READONLY_RUNTIME_PREFLIGHT.json'
    snap=json.loads(snap_path.read_text());assert snap['passed']and len(snap['mapped_ELF_paths'])==41
    root=Path(snap['module_file_paths']['numpy']).parent;prefix=Path(snap['python_realpath']).parents[1]
    assert str(root).startswith(str(prefix/'lib/python3.10/site-packages/numpy'))
    files={};numpy_paths=[];seeds=set(snap['mapped_ELF_paths'])
    for filename,row in snap['installed_files'].items():
        path=Path(filename);assert path.stat().st_size==row['bytes']and sha(path)==row['sha256'],'LOADED_SNAPSHOT_CHANGED:'+filename
        files[filename]=dict(bytes=row['bytes'],sha256=row['sha256'])
    for path in sorted(root.rglob('*')):
        if path.is_symlink()or not path.is_file():continue
        if path.suffix!='.py'and'.so'not in path.name:continue
        name=str(path);numpy_paths.append(name);files[name]=dict(bytes=path.stat().st_size,sha256=sha(path))
        if elf(path):seeds.add(name)
    assert len(numpy_paths)==510,'DECLARED_NUMPY_DOMAIN_CHANGED'
    readelf=Path('/usr/bin/readelf');assert readelf.is_file()
    details={};queue=sorted(seeds);edges=[];unresolved=[];name_cache={}
    for filename in seeds:name_cache.setdefault(Path(filename).name,set()).add(filename)
    while queue:
        filename=queue.pop(0)
        if filename in details:continue
        path=Path(filename).resolve();assert path.is_file()and elf(path)
        raw=subprocess.check_output([str(readelf),'-d',str(path)],timeout=5,stderr=subprocess.STDOUT)
        text=raw.decode();needed=re.findall(r'\(NEEDED\).*?\[(.*?)\]',text)
        soname=re.findall(r'\(SONAME\).*?\[(.*?)\]',text)
        search=[]
        for entry in re.findall(r'\((?:RPATH|RUNPATH)\).*?\[(.*?)\]',text):
            search += [Path(s.replace('${ORIGIN}',str(path.parent)).replace('$ORIGIN',str(path.parent)))for s in entry.split(':')if s]
        search += [path.parent,prefix/'lib',Path('/lib/x86_64-linux-gnu'),Path('/usr/lib/x86_64-linux-gnu')]
        details[filename]=dict(needed=needed,soname=soname[0]if soname else None,
                               dynamic_section_sha256=hashlib.sha256(raw).hexdigest())
        files[str(path)]=dict(bytes=path.stat().st_size,sha256=sha(path))
        if soname:name_cache.setdefault(soname[0],set()).add(str(path))
        for name in needed:
            candidates=[]
            for folder in search:
                q=folder/name
                if q.is_file():candidates.append(str(q.resolve()))
            observed=sorted(name_cache.get(name,set()))
            resolved=candidates[0]if candidates else observed[0]if len(observed)==1 else None
            if resolved is None:unresolved.append(dict(parent=filename,needed=name));continue
            assert Path(resolved).is_file()and elf(Path(resolved))
            edges.append([filename,name,resolved])
            name_cache.setdefault(name,set()).add(resolved)
            if resolved not in details and resolved not in queue:queue.append(resolved)
        assert len(details)<=256 and time.monotonic()-begin<120
    polynomial=[n for n in numpy_paths if'/polynomial/'in n]
    assert polynomial,'POLYNOMIAL_DOMAIN_MISSING'
    result=dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
        scope='COMPLETE_DECLARED_INSTALLED_NUMPY_PYTHON_NATIVE_DOMAIN_AND_STATIC_ELF_EDGES_NOT_RUNTIME_QUALIFICATION',
        passed=not unresolved,loaded_snapshot_path=str(snap_path.relative_to(R)),loaded_snapshot_sha256=sha(snap_path),
        interpreter=snap['python_realpath'],Python=snap['Python'],NumPy=snap['numpy_version'],
        numpy_root=str(root),numpy_domain_file_count=len(numpy_paths),numpy_polynomial_file_count=len(polynomial),
        numpy_file_paths=numpy_paths,installed_file_pins=files,
        declared_ELF_count=len(details),declared_ELF_dynamic_sections=details,DT_NEEDED_edges=edges,
        unresolved_DT_NEEDED=unresolved,loaded_snapshot_files_all_SHA_reverified=True,
        original_q_or_numpy_import_queries_DLOPEN_FFI_models_Source_physics_replay_audit=0,
        future_dlopen_and_original_runtime_alias_data_closure_qualified=False,
        external_file_bytes_remotely_recovered=False,
        no_portable_environment_or_complete_actual_runtime_claim=True,
        original120_mechanism20_new8_unchanged=True,readelf_sha256=sha(readelf),
        source_sha256=sha(Path(__file__)),wall_s=time.monotonic()-begin)
    raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=196608
    out=P/'NUMPY_FULL_STATIC_DOMAIN.json';assert not out.exists()
    with out.open('xb')as f:f.write(raw)
    print(json.dumps(dict(passed=not unresolved,numpy_files=len(numpy_paths),polynomial_files=len(polynomial),
        all_file_pins=len(files),ELF=len(details),needed_edges=len(edges),unresolved=len(unresolved),bytes=len(raw))))

if __name__=='__main__':main()
