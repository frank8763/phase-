"""Account constructor scans as paid prefix; guard later scan events once.

No scan, model or numeric library is called by adoption. This guard's accepted
events provide a conditional growth invariant, never physical qualification.
"""
import hashlib,json,os,struct,threading
from experiments.v2268_source_bound_record_schema.schema import sensor

def fingerprint(v):
    return (v.count,struct.pack('<d',float(v.d.time)),
            tuple((name,getattr(v.d,name).tobytes()) for name in
                  ('qpos','qvel','ctrl','mocap_pos','mocap_quat')),
            len(v.rows),len(v.contacts),len(v.commands))

def packet_bytes(row):
    return json.dumps(row,sort_keys=True,separators=(',',':'),allow_nan=False).encode()

class ScanFrontier:
    def __init__(self,vehicle):
        assert vehicle.count==0 and float(vehicle.d.time)==0.
        assert not hasattr(vehicle,'_source_bound_scan_frontier')
        self.v=vehicle;self.original=vehicle.scan
        self.owner=(os.getpid(),threading.get_ident());self.closed=False
        self.poisoned=False;self.active=False;self.last_live=-1
        self.adopted=len(vehicle.sensor_rows);self.accepted=0
        self.prefix=hashlib.sha256()
        # Do NOT impose unique ticks or floor(n/5)+2 on constructor records.
        # ALL accepted existing rows are charged by actual Capture.update.
        for row in vehicle.sensor_rows:
            sensor(row);assert row['native_tick']==0
            self.prefix.update(packet_bytes(row))
        self.seen=self.adopted
        self.adopted_sha256=self.prefix.hexdigest()
        vehicle._source_bound_scan_frontier=self
        vehicle.scan=self.scan

    def healthy(self):
        assert self.owner==(os.getpid(),threading.get_ident())
        assert not self.closed and not self.poisoned and not self.active
        assert len(self.v.sensor_rows)==self.seen,'UNACCOUNTED_SENSOR_APPEND'

    def scan(self):
        self.healthy();v=self.v;k=v.count
        self.active=True;self.poisoned=True
        try:
            assert type(k)is int and 0<=k<=60000 and k%5==0
            # One live t0 is allowed after any finite, already paid constructor
            # prefix. Thereafter at most one fresh scan per five native ticks.
            assert k>self.last_live,'DUPLICATE_OR_BACKWARD_LIVE_SCAN'
            before=fingerprint(v)
            value=self.original()
            assert fingerprint(v)==before,'SCAN_MUTATED_CANONICAL_STATE_OR_COUNTS'
            assert len(v.sensor_rows)==self.seen+1,'SCAN_APPEND_CARDINALITY'
            row=v.sensor_rows[-1];sensor(row)
            assert row['native_tick']==k and packet_bytes(value)==packet_bytes(row),'SCAN_RETURN_STORED_PACKET_MISMATCH'
            self.prefix.update(packet_bytes(row));self.seen+=1
            self.last_live=k;self.accepted+=1;self.poisoned=False
            return value
        finally:self.active=False

    def close(self):
        assert self.owner==(os.getpid(),threading.get_ident()) and not self.active
        self.closed=True  # Keep wrapper installed; no unguarded later scans.

    def summary(self):
        return dict(adopted_constructor_rows=self.adopted,
                    adopted_constructor_SHA256=self.adopted_sha256,
                    accepted_live_rows=self.accepted,last_live_native=self.last_live,
                    poisoned=self.poisoned,closed=self.closed,
                    guard_grants_no_Source_or_physical_authority=True)
