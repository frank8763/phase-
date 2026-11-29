"""Future read-only native callback predicate; no load, FFI call or admission."""
import hashlib
import json
import os
from pathlib import Path
import struct
import sys
import threading

SLOTS=('mjcb_act_bias','mjcb_act_dyn','mjcb_act_gain','mjcb_contactfilter',
       'mjcb_control','mjcb_passive','mjcb_sensor','mjcb_time',
       'mju_user_error','mju_user_free','mju_user_malloc','mju_user_warning')

def elf_slots(raw):
    """Parse pinned x86_64 ELF data only, without loading the shared object."""
    if len(raw)<64 or raw[:7]!=b'\x7fELF\x02\x01\x01':
        raise ValueError('CALLBACK_ELF64_LE_REQUIRED')
    h=struct.unpack_from('<16sHHIQQQIHHHHHH',raw)
    if h[1:4]!=(3,62,1) or h[9]!=56 or h[11]!=64:
        raise ValueError('CALLBACK_ELF_ABI')
    if h[10]>128 or h[12]>4096:
        raise ValueError('CALLBACK_ELF_TABLE_LIMIT')
    def region(offset,size):
        if offset<0 or size<0 or offset+size>len(raw):
            raise ValueError('CALLBACK_ELF_BOUNDS')
        return raw[offset:offset+size]
    region(h[5],h[9]*h[10]);region(h[6],h[11]*h[12])
    loads=[]
    for i in range(h[10]):
        p=struct.unpack_from('<IIQQQQQQ',raw,h[5]+56*i)
        if p[0]==1:
            if p[5]>p[6]:raise ValueError('CALLBACK_ELF_LOAD_SIZE')
            region(p[2],p[5])
            loads.append(dict(flags=p[1],offset=p[2],vaddr=p[3],
                              filesz=p[5],memsz=p[6]))
    if not any(p['offset']==p['vaddr']==0 and p['filesz']>=64 for p in loads):
        raise ValueError('CALLBACK_ELF_LOAD_ORIGIN')
    sections=[struct.unpack_from('<IIQQQQIIQQ',raw,h[6]+64*i)
              for i in range(h[12])]
    symbols={}
    for section in sections:
        if section[1]!=11:continue
        if section[9]!=24 or section[5]%24 or section[6]>=len(sections):
            raise ValueError('CALLBACK_ELF_DYNSYM')
        strings=sections[section[6]];names=region(strings[4],strings[5])
        table=region(section[4],section[5])
        for offset in range(0,len(table),24):
            name,info,other,shndx,value,size=struct.unpack_from('<IBBHQQ',table,offset)
            if name>=len(names):raise ValueError('CALLBACK_ELF_SYMBOL_NAME')
            end=names.find(b'\0',name)
            if end<0:raise ValueError('CALLBACK_ELF_SYMBOL_NAME')
            label=names[name:end].decode('ascii')
            if label not in SLOTS:continue
            if label in symbols or info&15!=1 or info>>4 not in (1,2) or not shndx or size!=8:
                raise ValueError('CALLBACK_ELF_SLOT_TYPE')
            if not any(p['flags']&2 and p['vaddr']<=value and value+8<=p['vaddr']+p['memsz'] for p in loads):
                raise ValueError('CALLBACK_ELF_SLOT_OUTSIDE_WRITABLE_LOAD')
            symbols[label]=value
    if set(symbols)!=set(SLOTS):raise ValueError('CALLBACK_ELF_SLOT_SET')
    return dict(slots=symbols,loads=loads,pointer_bytes=8)

def require_zero(words):
    """Pure byte predicate, also usable with explicitly synthetic test words."""
    if type(words)is not dict or set(words)!=set(SLOTS):
        raise ValueError('CALLBACK_NATIVE_SLOT_SCHEMA')
    for name in SLOTS:
        raw=words[name]
        if type(raw)is not bytes or len(raw)!=8:
            raise ValueError('CALLBACK_NATIVE_SLOT_WIDTH:'+name)
        if raw!=b'\0'*8:
            raise ValueError('CALLBACK_NATIVE_SLOT_NONZERO:'+name)
    return True

def mapped_addresses(text,path,st,layout):
    rows=[]
    for line in text.splitlines():
        fields=line.split(None,5)
        if len(fields)<5:raise ValueError('CALLBACK_SELF_MAP_SCHEMA')
        lo,hi=[int(x,16)for x in fields[0].split('-')]
        rows.append(dict(lo=lo,hi=hi,perms=fields[1],offset=int(fields[2],16),
                         device=fields[3],inode=int(fields[4]),
                         path=fields[5]if len(fields)==6 else ''))
    selected=[r for r in rows if r['path']==str(path)]
    device=f'{os.major(st.st_dev):02x}:{os.minor(st.st_dev):02x}'
    if not selected or any(r['device']!=device or r['inode']!=st.st_ino for r in selected):
        raise ValueError('CALLBACK_MAPPED_ELF_IDENTITY')
    zero=[r for r in selected if r['offset']==0 and r['perms'].startswith('r')]
    if len(zero)!=1:raise ValueError('CALLBACK_LOAD_BIAS')
    bias=zero[0]['lo']
    addresses={}
    for name,value in layout['slots'].items():
        address=bias+value
        mapped=[r for r in rows if r['lo']<=address and address+8<=r['hi']]
        if len(mapped)!=1 or mapped[0]['perms'][:2]!='rw':
            raise ValueError('CALLBACK_SLOT_NOT_READABLE_WRITABLE:'+name)
        # BSS may be an anonymous map, but only within this ELF's pinned writable
        # PT_LOAD; named foreign mappings cannot impersonate the object's BSS.
        if mapped[0]['path']not in ('',str(path)):
            raise ValueError('CALLBACK_SLOT_FOREIGN_MAPPING:'+name)
        if not any(p['flags']&2 and bias+p['vaddr']<=address and address+8<=bias+p['vaddr']+p['memsz'] for p in layout['loads']):
            raise ValueError('CALLBACK_SLOT_LOAD_RANGE:'+name)
        addresses[name]=address
    return addresses

def validate(np,mj,guard,binding_path,global_lock_fds):
    """Future CPU2/source-bound call only; returns a necessary predicate."""
    if(os.sched_getaffinity(0)!={2}or guard is None or not guard.active
       or guard.owner!=(os.getpid(),threading.get_ident())):
        raise ValueError('CALLBACK_CPU2_ACTIVE_SOURCE_REQUIRED')
    guard.pinned(Path(__file__).absolute())
    lock_code=Path(__file__).resolve().parents[2]/'experiments/v2279_joined_independent_auditor_binding/joined.py'
    guard.pinned(lock_code)
    from experiments.v2279_joined_independent_auditor_binding.joined import verify_locks
    verify_locks(global_lock_fds)
    _,binding_raw=guard.pinned(Path(binding_path).absolute())
    external=json.loads(binding_raw)
    if set(external)!={'scope','path','bytes','sha256'} or external['scope']!='V2322_NATIVE_CALLBACK_EXTERNAL_ELF':
        raise ValueError('CALLBACK_EXTERNAL_DESCRIPTOR_SCHEMA')
    from experiments.v2302_integrated_psf_capability import runtime_domain
    guard.pinned(Path(runtime_domain.__file__).absolute())
    prior=runtime_domain.validate(np,mj,guard)
    if sys.modules.get('mujoco')is not mj or type(external)is not dict:
        raise ValueError('CALLBACK_MODULE_OR_BINDING')
    # The caller must bind this external descriptor into its recovered core.
    path=Path(external['path'])
    if(path.is_symlink()or not path.is_file()or path!=Path(mj.__file__).resolve().parent/'libmujoco.so.3.9.0'
       or not path.resolve().is_relative_to(Path(sys.prefix).resolve())):
        raise ValueError('CALLBACK_EXTERNAL_ELF_PATH')
    before=path.stat();raw=path.read_bytes()
    if len(raw)!=external['bytes'] or hashlib.sha256(raw).hexdigest()!=external['sha256']:
        raise ValueError('CALLBACK_EXTERNAL_ELF_SHA')
    layout=elf_slots(raw)
    maps=Path('/proc/self/maps').read_text()
    addresses=mapped_addresses(maps,path,before,layout)
    fd=os.open('/proc/self/mem',os.O_RDONLY|os.O_CLOEXEC)
    try:words={name:os.pread(fd,8,addresses[name])for name in SLOTS}
    finally:os.close(fd)
    require_zero(words)
    after=path.stat()
    if(before.st_dev,before.st_ino,before.st_size,before.st_mtime_ns)!=(after.st_dev,after.st_ino,after.st_size,after.st_mtime_ns):
        raise ValueError('CALLBACK_EXTERNAL_ELF_CHANGED')
    verify_locks(global_lock_fds)
    return dict(necessary_assumptions_match=prior['necessary_assumptions_match'],
                native_callback_slots_null=True,slot_count=len(SLOTS),both_global_locks_checked=True,
                raw_read_bytes=8*len(SLOTS),FFI_calls=0,
                exception_size_qualified=False,model_authority=False)
