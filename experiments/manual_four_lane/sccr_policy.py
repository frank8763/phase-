"""Pinned frozen actors and enumerated original sensor compiler recipes."""
import ast
import copy
import hashlib
from pathlib import Path
import sys

R=Path(__file__).resolve().parents[2]
SCCR=R/'experiments/v2176_sccr_common_plant_component'
ACTOR=R/'experiments/v2165_sccr_dual_actor_component/actors.py'
MAX_QUERIES=11520


def actor_body():
    tree=ast.parse(ACTOR.read_bytes())
    nodes=[copy.deepcopy(n)for n in tree.body if
           isinstance(n,ast.ClassDef)and n.name=='FrozenActor'or
           isinstance(n,ast.Assign)and any(isinstance(t,ast.Name)and t.id=='SPECS'for t in n.targets)]
    if len(nodes)!=2:raise ValueError('EXACT_ORIGINAL_ACTOR_AND_SPECS_REQUIRED')
    changed=ast.Module(body=nodes,type_ignores=[])
    sites=[]
    for n in ast.walk(changed):
        if (isinstance(n,ast.Compare)and len(n.ops)==1 and isinstance(n.ops[0],ast.Lt)
                and isinstance(n.left,ast.Attribute)and isinstance(n.left.value,ast.Name)
                and n.left.value.id=='self'and n.left.attr=='calls'
                and len(n.comparators)==1 and isinstance(n.comparators[0],ast.Constant)
                and type(n.comparators[0].value)is int and n.comparators[0].value==3):
            sites.append(n)
    if len(sites)!=1:raise ValueError('EXACT_ORIGINAL_THREE_INFERENCE_FIXTURE_LIMIT')
    sites[0].comparators[0].value=MAX_QUERIES
    return (ast.unparse(ast.fix_missing_locations(changed))+'\n').encode()


def policy_body(method='SCCR'):
    raw=(SCCR/'policy.py').read_bytes()
    old=b"assert task['scope']=='SCCR_CP_SHARED_ROUTE_NONZERO_COMPONENT'and task['maximum_control_native']==10 and os.environ.get('CUDA_VISIBLE_DEVICES')==''"
    if method not in ('PSF','PCBF','SCCR','PRIEST'):raise ValueError('UNREGISTERED_SHARED_SENSOR_POLICY')
    new=("assert task['method']=="+repr(method)+"and task['native_limit']==60000 and task['stop_native']==2200 and os.environ.get('CUDA_VISIBLE_DEVICES')==''").encode()
    if raw.count(old)!=1:raise ValueError('EXACT_POLICY_CLOSED_FIXTURE_TASK_SEAM')
    raw=raw.replace(old,new,1)
    old=b"exec(compile(ast.Module(body=nodes,type_ignores=[]),str(ORIGINAL),'exec'),globals())"
    new=(b'from experiments.manual_four_lane.sccr_policy import actor_body, dependency_sha\n'
         b"exec(compile(actor_body(),str(ORIGINAL),'exec',dont_inherit=True),globals())")
    if raw.count(old)!=1:raise ValueError('EXACT_POLICY_ACTOR_FRAGMENT_SEAM')
    raw=raw.replace(old,new,1)
    for old,new in [(b"assert sha(path)==h,'FROZEN_ACTOR_HOST_DEPENDENCY_CHANGED'",
                     b"assert dependency_sha(path)==h,'FROZEN_ACTOR_HOST_DEPENDENCY_CHANGED'"),
                    (b"and sha(p)==self.pins[str(p)]",b"and dependency_sha(p)==self.pins[str(p)]")]:
        if raw.count(old)!=1:raise ValueError('EXACT_EXTERNAL_POLICY_HASH_SEAM')
        raw=raw.replace(old,new,1)
    compile(raw,str(SCCR/'policy.py'),'exec',dont_inherit=True)
    return raw


def dependency_sha(path):
    import context
    p=Path(path).absolute()
    if p.is_relative_to(R):return context.sha(p)
    if p.is_symlink()or not p.is_file():raise ValueError('EXACT_POLICY_DEPENDENCY_FILE')
    resolved=p.resolve()
    descriptor=context.SOURCE/'EXTERNAL_BINDING.json'
    st=descriptor.stat();signature=(st.st_dev,st.st_ino,st.st_size,st.st_mtime_ns,
        context.ACTIVE_EXEC_GUARD.source[str(descriptor.relative_to(R))])
    cached=getattr(context,'_manual_dependency_index',None)
    if cached is None or cached[0]!=signature:
        binding=context.frozen(descriptor,context.ACTIVE_EXEC_GUARD.source)
        roots=[Path(row['root']).resolve()for row in binding['package_roots']]
        extras={Path(row['path']).resolve():row['sha256']for row in binding['resolved_extra_libraries']}
        context._manual_dependency_index=(signature,roots,extras)
    else:_,roots,extras=cached
    if (not resolved.is_relative_to(Path(sys.prefix).resolve())and
            not(resolved in extras and resolved.is_relative_to(Path('/usr/lib').resolve()))):
        raise ValueError('POLICY_DEPENDENCY_OUTSIDE_BOUND_INTERPRETER_OR_SYSTEM_ELF')
    if not any(resolved.is_relative_to(root)for root in roots)and resolved not in extras:
        raise ValueError('POLICY_DEPENDENCY_NOT_IN_RECOVERED_EXTERNAL_BINDING')
    before=p.stat();raw=p.read_bytes();after=p.stat()
    fields=lambda s:(s.st_dev,s.st_ino,s.st_size,s.st_mtime_ns)
    if fields(before)!=fields(after):raise ValueError('POLICY_DEPENDENCY_CHANGED_DURING_READ')
    h=hashlib.sha256(raw).hexdigest()
    if resolved in extras and extras[resolved]!=h:raise ValueError('POLICY_EXTERNAL_ELF_CHANGED')
    return h


def register_sensor_fragments(guard):
 """Enumerated original sensor AST fragments; no producer function is called."""
 from experiments.v2264_derived_runtime_code_binding.code_identity import code_sha
 def function(path,name):
  _,raw=guard.pinned(path)
  return copy.deepcopy(next(n for n in ast.walk(ast.parse(raw))if isinstance(n,ast.FunctionDef)and n.name==name))
 def register(path,nodes,producer):
  _,origin=guard.pinned(path);_,transform=guard.pinned(producer)
  tree=ast.fix_missing_locations(ast.Module(body=nodes,type_ignores=[]))
  code=compile(tree,str(path),'exec',dont_inherit=True)
  h=code_sha(code)
  row=dict(role='exact_shared_sensor_AST',filename=str(path),code_sha256=h,
   origin=str(path.relative_to(R)),origin_sha256=hashlib.sha256(origin).hexdigest(),
   transform_source=str(producer.relative_to(R)),transform_source_sha256=hashlib.sha256(transform).hexdigest())
  if h in guard.derived and guard.derived[h]!=row:raise ValueError('AMBIGUOUS_SENSOR_FRAGMENT')
  guard.derived[h]=row
 root=R/'runtime/mk-mini/training'
 base=root/'envs/mkmini_indoor_room_astar_sac_env.py'
 depth=root/'envs/mkmini_real_indoor_phase3_depth_astar_sac_env.py'
 p6=root/'phase6_clean/envs/sensor_utils.py';p14=root/'phase14_lidar_depth_nav/envs/phase14_sensor_utils.py'
 p7=root/'phase7_camera_depth/envs/camera_depth_utils.py'
 p17=root/'phase17_fusion_safety_sac_nav/envs/mkmini_phase17c_lidar_camera_fusion_env.py'
 assemble=SCCR/'assemble.py'
 room='MkMiniIndoorRoomAStarSACEnv';camera='MkMiniRealIndoorPhase3DepthAStarSACEnv'
 names=['_get_obs','_goal_distance','_goal_angle','_waypoint_xy','_waypoint_distance','_waypoint_angle','_update_waypoint','_wrap_angle']
 for path,name,parent,methods in [(base,room,'object',names),(depth,camera,room,['_get_obs'])]:
  node=ast.ClassDef(name=name,bases=[ast.Name(id=parent,ctx=ast.Load())],keywords=[],body=[function(path,n)for n in methods],decorator_list=[])
  register(path,[node],assemble)
 singles=[(p6,['wrap_angle','get_camera_goal_features']),(p14,['wrap_angle','get_camera_goal_features']),
  (p7,['get_front_depth_summary']),(root/'phase6_clean/envs/mkmini_phase6_lidar_camera_astar_sac_env.py',['_get_camera_goal','_build_phase6_obs','_get_safety_feat']),
  (root/'phase7_camera_depth/envs/mkmini_phase7_depth_camera_aux_env.py',['_build_phase7_obs']),
  (root/'phase7_residual_camera_aux/envs/mkmini_phase7_residual_camera_aux_env.py',['_make_obs']),
  (p17,['_phase17c_get_camera_goal','_phase17c_build_obs','_phase17c_depth_summary'])]
 for path,names in singles:
  for name in names:register(path,[function(path,name)],assemble)
 register(depth,[function(depth,'_get_depth_features')],SCCR/'depth.py')
 noise=R/'experiments/v733_early_low_translation_scan/sensor_model.py'
 register(noise,[function(noise,'corrupt')],SCCR/'union_features.py')
 ray_names=['wrap_angle','point_in_obstacle','ray_cast_distance','get_lidar_features','get_camera_goal_features']
 producer=R/'experiments/v2164_sccr_measured_union_sensor/union.py'
 for path,names in [(p6,ray_names),(p14,ray_names),(p7,['get_front_depth_camera_features','get_front_depth_summary']),(p17,['_phase17c_get_depth','_phase17c_depth_summary']),(base,['_point_hits_obstacle','_simulate_lidar'])]:
  register(path,[function(path,n)for n in names],producer)
