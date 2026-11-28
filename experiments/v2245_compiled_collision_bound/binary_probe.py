"""Static ELF bytes/disassembly only. Never import or load MuJoCo."""
import base64,hashlib,importlib.metadata,json,os,subprocess,sys,zlib
from pathlib import Path
assert not any(n in sys.modules for n in ['mujoco','numpy','scipy','torch','jax'])
d=importlib.metadata.distribution('mujoco');files=[v for v in d.files if v.name.startswith('libmujoco.so')];assert len(files)==1
f=files[0];p=Path(d.locate_file(f));raw=p.read_bytes();h=hashlib.sha256(raw).hexdigest();assert raw[:4]==b'\x7fELF'
assert f.hash.mode=='sha256'and base64.urlsafe_b64encode(bytes.fromhex(h)).decode().rstrip('=')==f.hash.value
q=subprocess.run(['/usr/bin/objdump','-d','--disassemble=mj_maxContact',str(p)],capture_output=True,timeout=60);assert q.returncode==0 and len(q.stdout)<=65536
text=q.stdout.decode();symbol='<mj_maxContact>:'in text
print(json.dumps(dict(version=d.version,library_relative_path=str(f),library_bytes=len(raw),library_sha256=h,matches_installed_RECORD=True,objdump_sha256=hashlib.sha256(Path('/usr/bin/objdump').read_bytes()).hexdigest(),objdump_returncode=q.returncode,symbol_present=symbol,disassembly_bytes=len(q.stdout),disassembly_sha256=hashlib.sha256(q.stdout).hexdigest(),disassembly_zlib_base64=base64.b64encode(zlib.compress(q.stdout)).decode(),stderr_sha256=hashlib.sha256(q.stderr).hexdigest(),mujoco_import_or_native_load=False)))
