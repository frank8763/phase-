"""Installed-header metadata and text preprocessing only; never import mujoco."""
import ast,base64,hashlib,importlib.metadata,json,os,re,struct,subprocess,sys,zlib
from pathlib import Path
assert os.sched_getaffinity(0)=={5}
distribution=importlib.metadata.distribution('mujoco')
entries={str(p):p for p in distribution.files or()}
include=Path(distribution.locate_file('mujoco/include')).resolve()
assert include.is_relative_to(Path(sys.prefix).resolve())
headers=[];types=[];constants=[];total=0
for name,entry in entries.items():
    if not(name.startswith('mujoco/include/mujoco/')and name.endswith('.h')):continue
    path=Path(distribution.locate_file(entry));assert not path.is_symlink()and path.resolve().is_relative_to(include)
    raw=path.read_bytes();total+=len(raw);assert total<=2097152
    digest=hashlib.sha256(raw).digest();record=getattr(entry,'hash',None)
    record_match=None
    if record is not None and record.mode=='sha256':record_match=base64.urlsafe_b64encode(digest).decode().rstrip('=')==record.value
    assert record_match is not False
    headers.append(dict(path=name,bytes=len(raw),sha256=digest.hex(),matches_installed_RECORD=record_match))
    for i,line in enumerate(raw.decode().splitlines(),1):
        if re.search(r'\btypedef\b.*\bmjtSize\s*;',line):types.append(dict(header=name,line=i,text=line.strip()))
        if 'mjMAXCONPAIR'in line:constants.append(dict(header=name,line=i,text=line.strip()))
source=b'''#include <mujoco/mjxmacro.h>
#define X(name) #name,
V2243_BEGIN_SIZES
MJMODEL_SIZES
V2243_END_SIZES
#undef X
#define X(type,name,nr,nc) #type "|" #name "|" #nr "|" #nc,
#define XNV X
V2243_BEGIN_POINTERS
MJMODEL_POINTERS
V2243_END_POINTERS
'''
answer=subprocess.run(['cpp','-E','-P','-I',str(include),'-'],input=source,capture_output=True,timeout=30)
schema=None;error=None
if answer.returncode==0:
    text=answer.stdout.decode()
    try:
        def section(label):
            body=text.split('V2243_BEGIN_'+label,1)[1].split('V2243_END_'+label,1)[0]
            return ast.literal_eval('['+body+']')
        names=section('SIZES');pointers=[v.split('|')for v in section('POINTERS')]
        assert all(type(v)is str and re.fullmatch(r'[A-Za-z_][A-Za-z_0-9]*',v)for v in names)
        assert len(set(names))==len(names)and all(len(v)==4 for v in pointers)
        schema=dict(sizes=names,pointers=pointers)
    except BaseException as caught:error=repr(caught)
else:error=answer.stderr.decode(errors='replace')[:2000]
assert not any(k=='mujoco'or k.startswith('mujoco.')or k=='numpy'or k.startswith('numpy.')for k in sys.modules)
raw_schema=json.dumps(schema,separators=(',',':')).encode()
result=dict(scope='SDK_HEADER_METADATA_CPP_ONLY_NO_PACKAGE_IMPORT',version=distribution.version,
    headers=headers,header_bytes_read=total,mjtSize_typedef_witnesses=types,public_contact_constant_witnesses=constants,
    cpp_returncode=answer.returncode,cpp_stdout_sha256=hashlib.sha256(answer.stdout).hexdigest(),cpp_stderr_sha256=hashlib.sha256(answer.stderr).hexdigest(),schema_error=error,
    schema_canonical_bytes=len(raw_schema),schema_sha256=hashlib.sha256(raw_schema).hexdigest(),schema_zlib_base64=base64.b64encode(zlib.compress(raw_schema)).decode(),
    scalar_count=None if schema is None else len(schema['sizes']),pointer_count=None if schema is None else len(schema['pointers']),
    sys_byteorder=sys.byteorder,stdlib_int_bytes=struct.calcsize('i'),explicit_mujoco_imports_or_FFI_or_model_calls=0,
    installed_native_binary_upstream_tag_equivalence_proven=False)
print(json.dumps(result,separators=(',',':')))
