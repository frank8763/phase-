import sys
from pathlib import Path
from experiments.v2271_joined_initializer_recording_driver.driver_binding import RecordingGate as ParentGate,plan
from experiments.v2268_source_bound_record_schema.schema import sensor
R=Path(__file__).resolve().parents[2]
def validate(np,mj,guard):
 import context
 if guard is not context.ACTIVE_EXEC_GUARD:
  raise ValueError('FOREIGN_LIVE_RECORDING_GUARD')
 runtime_path=R/'experiments/v2302_integrated_psf_capability/runtime_domain.py'
 callback_path=R/'experiments/v2302_integrated_psf_capability/native_callbacks.py'
 runtime=context.load('manual_actual_assigned_runtime_predicates',runtime_path)
 callback=context.load('manual_actual_assigned_native_callbacks',callback_path)
 alias='experiments.v2302_integrated_psf_capability.runtime_domain'
 package=sys.modules.get('experiments.v2302_integrated_psf_capability')
 if package is None:
  import experiments.v2302_integrated_psf_capability as package
 old=sys.modules.get(alias)
 old_attr=getattr(package,'runtime_domain',None)
 sys.modules[alias]=runtime
 package.runtime_domain=runtime
 try:
  from experiments.manual_four_lane.method_artifacts import physical_bindings
  canonical=physical_bindings(context.METHOD)/'NATIVE_CALLBACK_ELF_BINDING.json'
  return callback.validate(np,mj,guard,canonical,context.GLOBAL_LOCK_FDS)
 finally:
  if old is None:
   sys.modules.pop(alias,None)
  else:
   sys.modules[alias]=old
  if old_attr is None:
   delattr(package,'runtime_domain')
  else:
   package.runtime_domain=old_attr
class RecordingGate(ParentGate):
 def capture_vehicle(self,vehicle):
  super().capture_vehicle(vehicle)
  if vehicle.count!=0 or float(vehicle.d.time)!=0 or len(vehicle.sensor_rows)!=2:
   self.sealed=True
   raise ValueError('ORIGINAL_ZERO_NATIVE_CONSTRUCTOR_SCAN_COUNT')
  for row in vehicle.sensor_rows:
   sensor(row)
 def before_actual(self):
  import context
  validate(sys.modules['numpy'],sys.modules['mujoco'],context.ACTIVE_EXEC_GUARD)
  if self.vehicle.count>=60000:
   raise ValueError('ORIGINAL_MAXIMUM_ACTUAL60000')
  return super().before_actual()
def timer_words(words,mj,guard):
 import hashlib,os,struct
 from experiments.v2302_integrated_psf_capability.native_callbacks import require_zero
 p=Path(sys.modules['mujoco._structs'].__file__).absolute()
 if p!=Path(mj.__file__).resolve().parent/'_structs.cpython-310-x86_64-linux-gnu.so'or p.is_symlink():
  raise ValueError('TIMER_BINDING_PATH')
 s=p.stat()
 raw=p.read_bytes()
 if len(raw)!=3348488 or hashlib.sha256(raw).hexdigest()!='b6875dcfef3f895f8c293f9d5e20d4da8e7e37df1f3bda201124c1f2951b6c63':
  raise ValueError('TIMER_BINDING_SHA')
 rows=[x.split(None,5)for x in Path('/proc/self/maps').read_text().splitlines()]
 rows=[x for x in rows if len(x)==6 and x[5]==str(p)]
 device=f'{os.major(s.st_dev):02x}:{os.minor(s.st_dev):02x}'
 if not rows or any((x[3]!=device or int(x[4])!=s.st_ino for x in rows)):
  raise ValueError('TIMER_MAP_IDENTITY')
 zero=[x for x in rows if int(x[2],16)==0]
 if len(zero)!=1:
  raise ValueError('TIMER_MAP_BIAS')
 address=int(zero[0][0].split('-')[0],16)+3156352
 if not any((int(x[0].split('-')[0],16)<=address and address+81<=int(x[0].split('-')[1],16)and(x[1]=='r-xp')for x in rows)):
  raise ValueError('TIMER_EXECUTABLE_MAP')
 if words['mjcb_time']!=struct.pack('<Q',address):
  raise ValueError('TIMER_FOREIGN_POINTER')
 fd=os.open('/proc/self/mem',os.O_RDONLY|os.O_CLOEXEC)
 try:
  if os.pread(fd,81,address)!=raw[3152256:3152337]:
   raise ValueError('TIMER_LIVE_CODE')
 finally:
  os.close(fd)
 a=p.stat()
 if(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)!=(a.st_dev,a.st_ino,a.st_size,a.st_mtime_ns):
  raise ValueError('TIMER_FILE_CHANGED')
 normalized=dict(words)
 normalized['mjcb_time']=bytes(8)
 require_zero(normalized)
 return True
