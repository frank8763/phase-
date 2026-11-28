"""One new linearized ideal surrogate; no old optimizer/model is imported."""
import datetime,hashlib,json,math,os,sys,time
from pathlib import Path

R=Path(__file__).resolve().parents[2]
assert os.sched_getaffinity(0)=={0}and os.environ.get('PHASE_REPO')==str(R)
assert not any(n in sys.modules for n in ['numpy','scipy','mujoco','torch','kernel','runtime'])
start=time.monotonic()
import numpy as np

root=R/'runs/v2177_priest_vector_orientation';p=root/'components/MATH'
paths=[p/n for n in ['straight_CHECKED_RETURN.json','left_bump_CHECKED_RETURN.json','left_bump_INPUT.json','COMPLETION.json','POST_MATH_STORAGE_BARRIER.json']]
values=[json.loads(q.read_text())for q in paths]
straight,left,inputs,closed,barrier=values
assert closed['closed']and barrier['passed']and straight['passed']and left['passed']
assert root.is_relative_to(R/'runs')
v=np.asarray(straight['speeds'],float);N=20;h=.5;K=1/1.32
assert v.shape==(21,)and len(left['poses'])==21
d=.5*h*(v[:-1]+v[1:]);Y=np.zeros((21,20));T=np.zeros((21,20))
for i in range(N):
    Y[i+1]=Y[i]+d[i]*T[i];Y[i+1,i]+=.5*d[i]**2
    T[i+1]=T[i];T[i+1,i]+=d[i]
free=np.arange(1,19);Y=Y[:,free];T=T[:,free]
reference=np.asarray(inputs['reference'],float);assert reference.shape==(104,)
target=reference[:63].reshape(21,3)[:,1]+2.
H=Y.T@Y/.6**2+T.T@T+np.eye(18)/K**2
b=Y.T@target/.6**2
C=np.vstack([Y[-1],T[-1]])
matrix=np.block([[H,C.T],[C,np.zeros((2,2))]])
rhs=np.r_[b,0.,0.]
solution=np.linalg.solve(matrix,rhs);k=solution[:18];y=Y@k;theta=T@k
residual=float(np.max(np.abs(matrix@solution-rhs)))
assert residual<=1e-10 and np.max(np.abs(C@k))<=1e-10
observed=np.asarray(left['poses'],float)
observed_y=observed[:,1]+2.;observed_k=np.asarray(left['curvatures'],float)[free]
reference_amplitude=float(np.max(np.abs(target)));observed_amplitude=float(np.max(np.abs(observed_y)))
predicted_amplitude=float(np.max(np.abs(y)))
assert reference_amplitude>0
source=R/'experiments/v2177_priest_vector_orientation/collocation.py'
source_runner=R/'experiments/v2177_priest_vector_orientation/runner.py'
result=dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
    scope='SAVED_RESULT_OBJECTIVE_SCALING_NEW_LINEARIZED_IDEAL_KKT_DIAGNOSIS_NOT_NLP_RERUN',
    passed_linear_KKT_residual=True,KKT_residual=residual,free_curvature_variables=18,
    endpoint_yaw_lateral_residual=float(np.max(np.abs(C@k))),
    reference_lateral_amplitude_m=reference_amplitude,saved_return_lateral_amplitude_m=observed_amplitude,
    predicted_linear_lateral_amplitude_m=predicted_amplitude,
    observed_fraction_of_reference=observed_amplitude/reference_amplitude,
    predicted_fraction_of_reference=predicted_amplitude/reference_amplitude,
    predicted_vs_saved_lateral_max_error_m=float(np.max(np.abs(y-observed_y))),
    predicted_vs_saved_yaw_max_error_rad=float(np.max(np.abs(theta-observed[:,2]))),
    predicted_vs_saved_curvature_max_error_m_inv=float(np.max(np.abs(k-observed_k))),
    saved_max_curvature_m_inv=float(np.max(np.abs(observed_k))),
    declared_Kmax=K,saved_fraction_of_declared_curvature_domain=float(np.max(np.abs(observed_k)))/K,
    original_objective_scales=dict(position_m=.6,heading_rad=1.,curvature_m_inv=K),
    surrogate_omits=['variable speed optimization','nonlinear curvature terms','active geometric constraints','acceleration constraint activity'],
    interpretation='Quantifies whether existing tiny lateral response is consistent with the declared curvature/heading regularization and fixed endpoints. No physical/fairness or causal mechanism claim; no tuning or new trajectory execution.',
    numerical_linalg_internal_work_unknown=True,old_NLP_solver_or_original_model_queries=0,
    original_modules_geometry_Allocator_Predictor_FFI_Source_plant_replay_audit=0,
    native_author_PRIEST=False,substantive_turning_or_navigation_qualified=False,
    input_SHA256={str(q.relative_to(R)):hashlib.sha256(q.read_bytes()).hexdigest()for q in [*paths,source,source_runner]},
    python=sys.version,numpy=np.__version__,wall_s=time.monotonic()-start)
raw=json.dumps(result,sort_keys=True,separators=(',',':')).encode()+b'\n';assert len(raw)<=8192
sys.stdout.buffer.write(raw)
