"""Kernel-enforced single CPU, including native libraries' affinity resets."""
import ctypes as C
import errno,os,platform
from pathlib import Path

def install():
 from experiments.v2333_manual_four_cpu import resource_policy as p
 cpu=p.assigned_cpu()
 if platform.machine()!='x86_64'or len(list(Path('/proc/self/task').iterdir()))!=1:
  raise ValueError('AFFINITY_SEAL_BEFORE_THREADS_X86_64')
 if os.sched_getaffinity(0)!={cpu}:raise ValueError('AFFINITY_SEAL_REAL_SINGLETON')
 class Filter(C.Structure):_fields_=[('code',C.c_ushort),('jt',C.c_ubyte),('jf',C.c_ubyte),('k',C.c_uint)]
 class Program(C.Structure):_fields_=[('len',C.c_ushort),('filter',C.POINTER(Filter))]
 # seccomp_data.arch offset4; nr offset0. Deny all native affinity mutation,
 # including x32 numbering; every new thread inherits the real singleton.
 instructions=[(0x20,0,0,4),(0x15,1,0,0xc000003e),(0x06,0,0,0x50000|errno.EPERM),
  (0x20,0,0,0),(0x54,0,0,0xbfffffff),(0x15,0,1,203),
  (0x06,0,0,0x50000|errno.EPERM),(0x06,0,0,0x7fff0000)]
 array=(Filter*len(instructions))(*(Filter(*row)for row in instructions));program=Program(len(instructions),array)
 libc=C.CDLL(None,use_errno=True);prctl=libc.prctl;prctl.restype=C.c_int
 if prctl(38,1,0,0,0)!=0:raise OSError(C.get_errno(),'NO_NEW_PRIVS')
 if prctl(22,2,C.byref(program),0,0)!=0:raise OSError(C.get_errno(),'SECCOMP_AFFINITY_SEAL')
 def unchanged(pid,mask):
  p._owned(pid)
  if set(mask)!={cpu}or os.sched_getaffinity(pid)!={cpu}:raise ValueError('AFFINITY_SEAL_NOT_ALREADY_CORRECT')
  # No setter is needed or allowed: the kernel already enforces this mask.
  return None
 p._setaffinity=unchanged
 return dict(cpu=cpu,kernel_denies_native_affinity_mutation=True,real_getter_unchanged=True)
