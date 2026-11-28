"""Original canonical binding, select the new guarded initializer scene only."""
import ast,os
from pathlib import Path
from context import R,C,load
exact=load

def physical_binding(output):
 import numpy as np
 from types import SimpleNamespace
 bound=exact('v1423_complete_frozen_adapter_binding',R/'experiments/v1115_coupled_complete_source/bindings.py');Adapter=bound.Adapter
 pinpath=R/'experiments/v1179_frozen_recovery_native/recovery_tools.py';pin=next(x for x in ast.parse(pinpath.read_text()).body if isinstance(x,ast.FunctionDef)and x.name=='pin');scope=dict(Path=Path,os=os);exec(compile(ast.Module(body=[pin],type_ignores=[]),str(pinpath),'exec'),scope);old=SimpleNamespace(np=np,pin=scope['pin'])
 factory=exact('v1423_canonical_scene_factory',C/'scene_binding.py');factory.O=output.parent
 replay=exact('v1423_exact_applied_control_replay',R/'experiments/v882_runtime_evidence_repair/physical.py').replay
 assert Path(Adapter.compute.__code__.co_filename).resolve()==R/'experiments/v1114_coupled_steering_mode/coupled_control.py'
 return old,Adapter,factory,replay
