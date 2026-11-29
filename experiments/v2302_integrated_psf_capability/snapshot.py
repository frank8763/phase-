"""Unadmitted t0 initializer."""
from pathlib import Path
import sys

R = Path(__file__).resolve().parents[2]
ANCHOR = R / 'runs/v2137_psf_progress_control/components/PSF/actual'
P = ANCHOR / 'physics'


def create_vehicle(out, task):
    import context
    from experiments.v2302_integrated_psf_capability.assembly import require_driver_entry
    require_driver_entry()
    proof = context.frozen(context.SOURCE/'SNAPSHOT_BINDING.json',
                           context.ACTIVE_EXEC_GUARD.source)
    if (proof.get('initializer') != 'CANONICAL_NATIVE_ZERO_MJB'
            or proof.get('passed') is not True):
        raise ValueError('SNAPSHOT_NOT_QUALIFIED')
    context.snapshot_inputs(task)
    import numpy as np
    import mujoco as mj
    from types import SimpleNamespace
    paths = [P/n for n in
             ('scene_model.mjb','PATCHED_ASSEMBLY.xml','MODEL_BUILD_CONTRACT.json','SETUP.json')]
    paths += [ANCHOR/'INITIAL_FULL_STATE.npz',P/'INITIAL_STATE.npz']
    for p in paths:
        context.ACTIVE_EXEC_GUARD.pinned(p)
    sys.path.insert(0,str(R/'experiments/v858_nav2_verified'))
    module = context.load('V2302_canonical_vehicle_methods',
                          R/'experiments/v858_nav2_verified/vehicle.py')
    v = object.__new__(module.Vehicle)
    v.out = Path(out);v.out.mkdir(exist_ok=False)
    setup = context.read(P/'SETUP.json')
    from experiments.v2302_integrated_psf_capability.runtime_domain import validate
    validate(np,mj,context.ACTIVE_EXEC_GUARD)
    v.m = mj.MjModel.from_binary_path(str(paths[0]))
    v.d = mj.MjData(v.m);v.native = mj.mj_step
    v.spec = mj.mjtState.mjSTATE_INTEGRATION
    with np.load(P/'INITIAL_STATE.npz',allow_pickle=False) as z:
        v.initial = z['state'].copy()
    mj.mj_setState(v.m,v.d,v.initial,v.spec);mj.mj_forward(v.m,v.d)
    with np.load(ANCHOR/'INITIAL_FULL_STATE.npz',allow_pickle=False) as z:
        for key in z.files:
            expected=np.asarray(z[key]);actual=np.asarray(getattr(v.d,key))
            if actual.dtype!=expected.dtype or actual.shape!=expected.shape or actual.tobytes()!=expected.tobytes():
                raise ValueError('INITIAL_BITS:'+key)
    v.case=setup['case'];v.seed=task['seed'];v.known=setup['known'];v.noise=setup['noise']
    v.dt=float(v.m.opt.timestep)
    if v.dt!=.01 or float(v.d.time)!=0:raise ValueError('SNAPSHOT_INITIAL_CLOCK')
    env=SimpleNamespace(model=v.m,data=v.d,inner=SimpleNamespace(goal_threshold=.9),
        rect_obstacles=np.asarray(v.known['known_rectangles'],np.float32),
        circle_obstacles=np.asarray(v.known['known_circles'],np.float32))
    env._phase19_object_chain=lambda:[env]
    v.env=env
    actor=context.load('V2302_original_actor',R/'experiments/v855_renewal_worker/dynamic_scene.py')
    v.actor=actor.Actor(setup['actor'],env,v.known['known_rectangles'],v.known['known_circles'],mj)
    catalog=context.load('V2302_original_contact_catalog',R/'experiments/v855_renewal_worker/dynamic_contact.py')
    v.catalog=catalog.GeometryCatalog(v.m,mj,paths[1])
    v.geometry=module.SelfGeometry(v.m,mj);v.audit=module.Audit()
    v.audit.begin(env,v.out,'NAV2_NATIVE_BODY_CONTROL')
    control=context.load('V2302_original_steering_encoder',R/'experiments/v958_hold_steering_contract/vehicle_control.py')
    q=np.asarray(setup['steering_qpos_addresses']);dq=np.asarray(setup['steering_qvel_addresses'])
    v.adapter=control.Adapter(v.m,mj,v.dt,encoders=lambda:(v.d.qpos[q].copy(),v.d.qvel[dq].copy()))
    v.steering_sample=lambda:np.r_[v.d.qpos[q],v.d.qvel[dq]]
    v.static={n:getattr(v.m,n).copy()for n in ('geom_pos','geom_quat','geom_size','geom_contype','geom_conaffinity')}
    v.first_detection=None;v.discovered_travel=0.;v.previous_xy=None
    v.count=v.bad=0;v.min_clear=v.min_self=1e6
    v.rows=[];v.contacts=[];v.commands=[];v.sensor_rows=[]
    for p in paths[:4]:
        with (v.out/p.name).open('xb') as stream:
            stream.write(p.read_bytes())
    np.savez_compressed(v.out/'INITIAL_STATE.npz',state=v.initial)
    exact=context.load('V2302_original_exact_lidar',R/'experiments/v887_exact_lidar_software/exact_lidar.py')
    module.get_lidar_features=exact.get_lidar_features
    v.check();v.scan();v.scan()
    return v
