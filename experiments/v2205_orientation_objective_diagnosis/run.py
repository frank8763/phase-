"""Readonly namespace launcher for the fixed ideal diagnostic only."""
import hashlib,importlib.util,json,os,subprocess
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent;P=R/'runs/v2152_weekend_research_program'
assert os.sched_getaffinity(0)=={5}
out=P/'ORIENTATION_OBJECTIVE_DIAGNOSIS.json';assert not out.exists()
spec=importlib.util.spec_from_file_location('v2205_original_readonly_Phase_namespace',R/'tools/isolate.py')
namespace=importlib.util.module_from_spec(spec);spec.loader.exec_module(namespace)
result=subprocess.run(['taskset','-c','0','nice','-n','19',*namespace.command(C/'worker.py',writable=False)],cwd=R,capture_output=True,timeout=120)
assert len(result.stdout)+len(result.stderr)<=8192
if result.returncode or result.stderr:
    raw=json.dumps(dict(passed=False,scope='ONE_LINEARIZED_IDEAL_DIAGNOSTIC_FAILURE',returncode=result.returncode,
        stdout=result.stdout.decode(errors='replace'),stderr=result.stderr.decode(errors='replace'),
        original_models_Source_physics=0),separators=(',',':')).encode()+b'\n'
    assert len(raw)<=8192
    with out.open('xb')as f:f.write(raw)
    raise AssertionError('IDEAL_DIAGNOSTIC_FAILURE_RETAINED_NO_RETRY')
value=json.loads(result.stdout)
with out.open('xb')as f:f.write(result.stdout)
print(json.dumps({k:value[k]for k in ['reference_lateral_amplitude_m','saved_return_lateral_amplitude_m','predicted_linear_lateral_amplitude_m','predicted_vs_saved_lateral_max_error_m','saved_fraction_of_declared_curvature_domain','KKT_residual']}))
