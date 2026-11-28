"""Source-conditioned integer length proof; no sampled physical/numeric data."""
import hashlib,json,os,sys,time
from pathlib import Path
ANCHORS={
 'Modules/_json.c':['return PyFloat_Type.tp_repr(obj);'],
 'Objects/floatobject.c':['float_repr(PyFloatObject *v)',"'r', 0",'Py_DTSF_ADD_DOT_0','(reprfunc)float_repr'],
 'Lib/json/encoder.py':['_repr=float.__repr__','return _repr(o)'],
 'Python/pystrtod.c':['precision = 17;',"case 'r':",'mode = 0;','decpt <= -4 || decpt > 16'],
 'Python/dtoa.c':['0 ==> shortest string that yields d when read in','rounded to nearest.'],
 'LICENSE':['PYTHON SOFTWARE FOUNDATION LICENSE VERSION 2']}
def main():
 assert os.sched_getaffinity(0)=={0};started=time.monotonic();upstream=json.loads(sys.argv[1]);assert len(upstream)==6
 assert sum(len(x['content'].encode())for x in upstream)<=524288
 witnesses=[]
 for row in upstream:
  text=row['content'];found=[]
  for needle in ANCHORS[row['path']]:
   i=text.find(needle);assert i>=0,(row['path'],needle)
   found.append(dict(anchor=needle,line=text[:i].count('\n')+1))
  witnesses.append(dict(path=row['path'],url=row['url'],bytes=len(text.encode()),received_UTF8_sha256=hashlib.sha256(text.encode()).hexdigest(),anchors=found))
 # Integer inequalities supporting binary64 decimal precision/exponent claims.
 assert 10**15<2**53<10**16
 assert 10**308<2**1024<10**309
 assert 10**323<2**1074<10**324
 # repr fixed notation has decimal-point position d in [-3,16].
 # The digit sequence length n<=17 comes from binary64 roundtrip sufficiency
 # plus shortest mode0. Enumerate all abstract lengths, NOT floating values.
 fixed=[];exp=[]
 for sign in [0,1]:
  for n in range(1,18):
   for d in range(-3,17):
    start=d-1 if d<=0 else 0
    end=max(n,d+1)  # ADD_DOT_0 in fixed notation only
    width=sign+(end-start)+1  # one decimal point
    fixed.append(dict(sign=sign,digits=n,decimal_point=d,width=width))
   for e in range(-324,309):
    # At most one decimal point; padding exponent to at least2 digits.
    width=sign+n+int(n>1)+2+max(2,len(str(abs(e))))
    exp.append(dict(sign=sign,digits=n,exponent=e,width=width))
 maximum_fixed=max(x['width']for x in fixed);maximum_exp=max(x['width']for x in exp)
 assert maximum_fixed==23 and maximum_exp==24
 # Closed field/key/punctuation counts; do not call old schema/readout helpers.
 keys=('native_tick','time','xy','yaw','ranges','raw_lidar')
 scalar_bound=24;floats=68
 sensor_compact=2+sum(len(json.dumps(k))+1 for k in keys)+5+6+63+5+floats*scalar_bound
 sensor_default=sensor_compact+6+5+63
 command_compact=2+5+5*scalar_bound+5;command_default=command_compact+5
 command_indented_singleton=6+5*(4+scalar_bound+2)+(4+5+1)+5
 assert(sensor_compact,sensor_default,command_compact,command_default,command_indented_singleton)==(1766,1840,132,137,171)
 assert sensor_default<4096 and command_indented_singleton<192<256
 host=dict(version=sys.version,implementation=sys.implementation.name,cache_tag=sys.implementation.cache_tag,repr_style=sys.float_repr_style,mant_dig=sys.float_info.mant_dig,radix=sys.float_info.radix,max_exp=sys.float_info.max_exp,min_exp=sys.float_info.min_exp)
 assert host['implementation']=='cpython'and host['repr_style']=='short'and host['mant_dig']==53 and host['radix']==2 and host['max_exp']==1024 and host['min_exp']==-1021
 print(json.dumps(dict(scope='SOURCE_CONDITIONED_BINARY64_JSON_LENGTH_DERIVATION_NOT_PHYSICAL_CAPACITY',source_anchors_passed=True,primary_received_source=witnesses,host_observations=host,roundtrip_significant_digit_sufficiency=17,source_shortest_mode=0,scientific_exponent_range=[-324,308],fixed_decimal_point_range=[-3,16],abstract_fixed_cases=len(fixed),abstract_exponential_cases=len(exp),maximum_fixed=maximum_fixed,maximum_exponential=maximum_exp,finite_float_token_upper=24,closed_schema_upper=dict(sensor_compact=sensor_compact,sensor_default=sensor_default,command_compact=command_compact,command_default=command_default,command_indented_singleton=command_indented_singleton),original_24_4096_256_not_changed=True,argument_is_source_conditioned_inference_not_exhaustive_float_test=True,deployed_binary_matches_upstream_proven=False,ambient_encoder_global_identity_qualified=False,error_chain_strings_initializer_contacts_full_capacity_qualified=False,no_original_scan_command_or_saved_readout_rerun=True,source_model_numeric_native_replay_audit=0,formal48_executed=0,wall_s=time.monotonic()-started),separators=(',',':')))
if __name__=='__main__':main()
