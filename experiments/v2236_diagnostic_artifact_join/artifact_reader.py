"""Independent stdlib diagnostic reader; no recorder/writer imports or execution."""
import ast,hashlib,io,json,math,struct,zipfile
FIELDS={'time','qpos','qvel','ctrl','mocap_pos','mocap_quat'}
STAGES=('before_state','immediate_native_state','after_state')
def sha(raw):return hashlib.sha256(raw).hexdigest()

def typed(node):
    assert type(node)is list and len(node)==2
    tag,value=node
    if tag=='F64':
        assert type(value)is str and len(value)==16
        return struct.unpack('>d',bytes.fromhex(value))[0]
    if tag in ('LIST','TUPLE'):
        assert type(value)is list
        result=[typed(v)for v in value]
        return result if tag=='LIST'else tuple(result)
    if tag=='DICT':
        assert type(value)is list and all(type(v)is list and len(v)==2 and type(v[0])is str for v in value)
        assert len({v[0]for v in value})==len(value)
        return{k:typed(v)for k,v in value}
    assert tag=='VALUE'and(value is None or type(value)in(str,bool,int))
    return value

def state(raw):
    assert len(raw)<=262144
    result={}
    with zipfile.ZipFile(io.BytesIO(raw))as z:
        names=z.namelist();assert len(names)==6 and set(names)=={k+'.npy'for k in FIELDS}
        for name in names:
            info=z.getinfo(name);assert info.file_size<=16384
            b=z.read(name);assert b[:6]==b'\x93NUMPY'
            version=tuple(b[6:8]);assert version in ((1,0),(2,0))
            width=2 if version==(1,0)else 4
            n=int.from_bytes(b[8:8+width],'little');offset=8+width+n
            header=ast.literal_eval(b[8+width:offset].decode('latin1'))
            assert set(header)=={'descr','fortran_order','shape'}
            assert header['descr']=='<f8'and header['fortran_order']is False
            shape=header['shape'];assert type(shape)is tuple and all(type(v)is int and v>=0 for v in shape)
            payload=b[offset:];assert len(payload)==8*math.prod(shape)<=8192
            key=name[:-4];assert key!='time'or shape==()
            result[key]=dict(shape=shape,bytes=payload)
    return result

def verify(receipt,files,*,expected_shapes,canonical_last=None):
    assert receipt['complete_available_diagnostics']is True
    assert receipt['complete_original_failure_capture']is False
    assert receipt['no_native_continuation_authorized']is True
    bound=receipt['file_SHA256'];assert set(bound)<=set(files)
    assert all(sha(files[k])==v for k,v in bound.items())
    metadata=typed(json.loads(files[receipt['metadata_path']]))
    available=metadata['available_state_names'];missing=metadata['missing_state_names']
    assert available==receipt['available_state_names']and missing==receipt['missing_state_names']
    assert len(set(available))==len(available)and len(set(missing))==len(missing)
    assert set(available).isdisjoint(missing)and set(available)|set(missing)==set(STAGES)
    assert {'before_state','after_state'}<=set(available)
    prefix=receipt['metadata_path'].rsplit('_RECORD.json',1)[0]
    expected={prefix+'_'+s+'.npz'for s in available}|{receipt['metadata_path']}
    assert set(bound)==expected
    states={s:state(files[prefix+'_'+s+'.npz'])for s in available}
    for s,arrays in states.items():
        assert set(arrays)==FIELDS and {k:v['shape']for k,v in arrays.items()}==expected_shapes
    status=metadata['native_status'];assert status==receipt['native_status']and status in ('RETURNED','NOT_CALLED','INFLIGHT_UNKNOWN')
    for k in ('count_before','count_after','canonical_rows_before','canonical_rows_after'):
        assert type(metadata[k])is int and metadata[k]>=0
    dc=metadata['count_after']-metadata['count_before'];dr=metadata['canonical_rows_after']-metadata['canonical_rows_before']
    assert dc in (0,1)and dr in (0,1)
    consistent=(dc==1 if status=='RETURNED'else dc==0 if status=='NOT_CALLED'else None)
    assert metadata['count_consistent_with_known_return']is consistent
    assert metadata['canonical_row_appended']is(dr==1)
    assert metadata['canonical_missing_row_not_fabricated']is True
    assert metadata['sticky_native_block_after_step_exception']is True
    assert metadata['record_is_diagnostic_not_physical_continuation_authority']is True
    if 'immediate_native_state'in available:assert status=='RETURNED'
    if status=='INFLIGHT_UNKNOWN':assert 'immediate_native_state'in missing
    if dr:
        assert canonical_last is not None and canonical_last==states['after_state'],'UNBOUND_CANONICAL_ROW'
    else:assert canonical_last is None
    return dict(native_status=status,count_delta=dc,canonical_row_delta=dr,
                known_returned_gapped_prefix=status=='RETURNED'and(dr==0 or dc==0),
                integration_count_unknown=status=='INFLIGHT_UNKNOWN',
                available_state_names=available,missing_state_names=missing,
                state_payload_SHA256={s:{k:sha(v['bytes'])for k,v in a.items()}for s,a in states.items()},
                diagnostic_consistent=True,physical_replay_audit_qualified=False,
                native_continuation_authorized=False)
