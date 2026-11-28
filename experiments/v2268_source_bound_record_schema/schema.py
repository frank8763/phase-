"""Read-only type/byte acceptance contract for original stored record rows.

No policy/measurement/native callback, codec or capture amount is changed.
Checking a saved prefix does not prove all future records or physical capacity.
"""
import json,math
SENSOR_KEYS=('native_tick','time','xy','yaw','ranges','raw_lidar')
FLOAT_TEXT=24
SENSOR_COMPACT_UPPER=2+5+sum(len(json.dumps(k))+1 for k in SENSOR_KEYS)+6+63+68*FLOAT_TEXT+5
SENSOR_DEFAULT_UPPER=SENSOR_COMPACT_UPPER+6+5+63
COMMAND_COMPACT_UPPER=2+5+5*FLOAT_TEXT+5
COMMAND_DEFAULT_UPPER=COMMAND_COMPACT_UPPER+5
COMMAND_INDENTED_SINGLETON_UPPER=192
assert SENSOR_COMPACT_UPPER==1766 and SENSOR_DEFAULT_UPPER==1840
assert COMMAND_COMPACT_UPPER==132 and COMMAND_DEFAULT_UPPER==137
assert SENSOR_DEFAULT_UPPER<4096 and COMMAND_INDENTED_SINGLETON_UPPER<256

def floating(value):
    assert type(value)is float and math.isfinite(value),'RECORD_SCALAR_NOT_FINITE_PYTHON_FLOAT'
    text=json.dumps(value,allow_nan=False);assert len(text)<=FLOAT_TEXT,'F64_JSON_TEXT_WIDER_THAN_DECLARED_ACCEPTANCE_CONTRACT'
    return len(text)
def sensor(row):
    assert type(row)is dict and set(row)==set(SENSOR_KEYS),'RECORD_SENSOR_KEYS'
    tick=row['native_tick'];assert type(tick)is int and 0<=tick<=60000 and tick%5==0,'RECORD_SENSOR_TICK_DOMAIN'
    assert type(row['xy'])is list and len(row['xy'])==2
    assert type(row['ranges'])is list and type(row['raw_lidar'])is list and len(row['ranges'])==len(row['raw_lidar'])==32
    values=[row['time'],*row['xy'],row['yaw'],*row['ranges'],*row['raw_lidar']];assert len(values)==68
    widths=[floating(v)for v in values]
    assert abs(row['time']-.01*tick)<=1e-8,'RECORD_SENSOR_CLOCK'
    assert all(0<=v<=3.00000001 for v in row['ranges'])and all(0<=v<=1.00000001 for v in row['raw_lidar'])
    compact=len(json.dumps(row,separators=(',',':'),allow_nan=False).encode());default=len(json.dumps(row,allow_nan=False).encode())
    assert compact<=SENSOR_COMPACT_UPPER and default<=SENSOR_DEFAULT_UPPER
    return dict(compact=compact,default=default,max_float_text=max(widths),native=tick)
def command(row):
    assert type(row)is list and len(row)==6 and type(row[5])is bool,'RECORD_COMMAND_SHAPE_OR_BOOL'
    widths=[floating(v)for v in row[:5]]
    compact=len(json.dumps(row,separators=(',',':'),allow_nan=False));default=len(json.dumps(row,allow_nan=False));indented=len(json.dumps([row],indent=2,allow_nan=False))
    assert compact<=COMMAND_COMPACT_UPPER and default<=COMMAND_DEFAULT_UPPER and indented<=COMMAND_INDENTED_SINGLETON_UPPER
    return dict(compact=compact,default=default,indented_singleton=indented,max_float_text=max(widths))
