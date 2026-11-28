"""Copy exposed contact data; never classify, recompute or assume freshness."""
import hashlib,json
from experiments.v2233_raw_contact_diagnostics.metadata_bits import bits

class ContactBuffers:
    def __init__(self,vehicle):
        self.vehicle=vehicle
        # Static provenance copied once, never supplied to the policy frontend.
        self.catalog=vehicle.catalog.audit()
        self.catalog_sha256=hashlib.sha256(json.dumps(self.catalog,sort_keys=True,separators=(',',':'),allow_nan=False).encode()).hexdigest()
        self.geom_count=len(self.catalog['geoms'])
        assert self.geom_count>0

    def read(self,stage):
        result=dict(stage=stage,captured=False,buffer_is_as_exposed_not_recomputed=True,
                    final_state_collision_freshness_proven=False,catalog_sha256=self.catalog_sha256)
        try:
            data=self.vehicle.d;n=int(data.ncon)
            assert n>=0 and data.ncon==n and not isinstance(data.ncon,bool)
            rows=[]
            for contact in data.contact:
                a,b=int(contact.geom1),int(contact.geom2)
                assert contact.geom1==a and contact.geom2==b
                assert 0<=a<self.geom_count and 0<=b<self.geom_count
                position=[bits(v)for v in contact.pos];assert len(position)==3
                rows.append(dict(geom1=a,geom2=b,distance_f64_bits=bits(contact.dist),position_f64_bits=position))
            assert len(rows)==n==int(data.ncon),'CONTACT_BUFFER_COUNT_CHANGED'
            result.update(captured=True,ncon=n,contacts=rows,known_empty=(n==0))
        except BaseException as error:result['capture_error']=repr(error)
        return result

def matches_original_frame(buffer,appended):
    if not buffer.get('captured')or len(appended)!=1:return False
    frame=appended[0]
    if len(frame)!=buffer['ncon']:return False
    for raw,old in zip(buffer['contacts'],frame):
        if len(old)!=4 or [raw['geom1'],raw['geom2']]!=list(old[:2])or raw['distance_f64_bits']!=bits(old[3]):return False
    return True
