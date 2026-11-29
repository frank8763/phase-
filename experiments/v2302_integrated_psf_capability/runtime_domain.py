"""Necessary runtime assumptions for exception analysis, NOT a size proof."""
import os
import threading
from pathlib import Path
from types import BuiltinFunctionType

OPTIONS={'edgeitems':3,'threshold':1000,'floatmode':'maxprec','precision':8,
 'suppress':False,'linewidth':75,'nanstr':'nan','infstr':'inf','sign':'-',
 'formatter':None,'legacy':False,'override_repr':None}
GETTERS=('get_mjcb_act_bias','get_mjcb_act_dyn','get_mjcb_act_gain',
 'get_mjcb_contactfilter','get_mjcb_control','get_mjcb_passive','get_mjcb_sensor',
 'get_mjcb_time','get_mju_user_free','get_mju_user_malloc','get_mju_user_warning')

def values(options,error_callback,callbacks):
 if type(options)is not dict or set(options)!=set(OPTIONS):
  raise ValueError('RUNTIME_PRINT_OPTION_SCHEMA')
 for name,expected in OPTIONS.items():
  actual=options[name]
  if type(actual)is not type(expected)or actual!=expected:
   raise ValueError('RUNTIME_PRINT_DOMAIN:'+name)
 if error_callback is not None:
  raise ValueError('RUNTIME_NUMPY_ERROR_CALLBACK')
 if type(callbacks)is not dict or set(callbacks)!=set(GETTERS):
  raise ValueError('RUNTIME_PUBLIC_CALLBACK_SCHEMA')
 if any(value is not None for value in callbacks.values()):
  raise ValueError('RUNTIME_PUBLIC_PYTHON_CALLBACK')
 # Acceptance states assumptions only. It never grants a recorder/Source gate.
 return dict(necessary_assumptions_match=True,exception_size_qualified=False,
             model_authority=False)

def fatal_type(error):
 if(type(error)is not type or not issubclass(error,Exception)
    or error.__repr__ is not BaseException.__repr__
    or error.__str__ is not BaseException.__str__
    or type(error.__qualname__)is not str or len(error.__qualname__)>128
    or type(error.__module__)is not str or len(error.__module__)>128):
  raise ValueError('RUNTIME_FATAL_REPR_DOMAIN')

def validate(np,mj,guard):
 if(os.sched_getaffinity(0)!={2}or guard is None or not guard.active
    or guard.owner!=(os.getpid(),threading.get_ident())):
  raise ValueError('RUNTIME_DOMAIN_CPU2_LIVE_SOURCE_REQUIRED')
 guard.pinned(Path(__file__).absolute())
 fatal_type(mj.FatalError)
 callbacks={}
 for name in GETTERS:
  getter=getattr(mj,name)
  if type(getter)is not BuiltinFunctionType:
   raise ValueError('RUNTIME_CALLBACK_GETTER_REPLACED')
  callbacks[name]=getter()
 return values(np.get_printoptions(),np.geterrcall(),callbacks)
