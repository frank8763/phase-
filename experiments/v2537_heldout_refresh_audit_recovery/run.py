"""Rebuild the refined authority spans and compare original physical prefixes."""
import gzip
import hashlib
import json
import os

import numpy as np

from dispatch import EXP,KEY,LIVE,OUT,REFRESH,ROOT,SCREEN,load


def load_auditor():
    changes=load(EXP/"v2535_heldout_dynamic_live_periodic_refresh/refresh.py","phase_v2535_refresh")
    changes.bind(KEY)
    audit=load(EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py","phase_v2533_independent_audit")
    audit.LIVE=REFRESH
    audit.modules=changes.mover.modules
    audit.execute=changes.mover.execute
    return audit


def main():
    assert os.sched_getaffinity(0)=={2} and os.environ["PHASE_REPO"]==str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino!=int(os.environ["PHASE_HOST_NET_INODE"])
    base=load(EXP/"v2323_global_static_pair/dispatch.py")
    new=REFRESH/KEY/"drive"
    old=LIVE/KEY/"drive"
    out=OUT/"drive"
    out.mkdir()
    with base.locks():
        for name,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest()==expected,name
        load_auditor().audit(out,KEY)
        result=base.read(out/"TRAJECTORY_AUDIT.json")
        registered=base.read(SCREEN/"drive/RESULT.json")["conditions"][KEY]
        new_rows=[json.loads(s) for s in (new/"MOVING_CERTIFICATES.jsonl").read_text().splitlines()]
        stop=registered["native"]
        assert stop==3860
        for n in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"):
            with np.load(old/"vehicle/NATIVE_TRACE.npz",allow_pickle=False) as a, np.load(
                new/"vehicle/NATIVE_TRACE.npz",allow_pickle=False,
            ) as b:
                assert np.array_equal(a[n][:stop],b[n][:stop]),n
        with gzip.open(old/"vehicle/SENSORS.json.gz","rt") as a, gzip.open(
            new/"vehicle/SENSORS.json.gz","rt",
        ) as b:
            assert json.load(a)[:stop//5+1]==json.load(b)[:stop//5+1]
        refreshes=[r for r in new_rows if r.get("certificate",{}).get("periodic_refresh")]
        refreshed,=refreshes
        assert refreshed["tick"]==stop and refreshed["certificate"]["admitted"]
        assert refreshed["certificate"]["request"]==registered["baseline"]["request"]
        assert result["passed"] and new_rows[-1]["normal_native"]-stop==5
        with (out/"RESULT.json").open("x") as stream:
            json.dump({**result,"exact_common_physical_steps":stop,"additional_moving_steps":5,
                       "qualified_refresh":refreshed},stream,indent=2,allow_nan=False)
            stream.write("\n")


if __name__=="__main__":
    main()
