"""Reconstruct the adaptive run and verify its exact original physical prefix."""
import gzip
import json
from pathlib import Path
import sys

import numpy as np

from dispatch import EXP,LIVE,OUT,load
from speed_bank import mover,registered


if __name__=="__main__":
    output,key=Path(sys.argv[1]),sys.argv[2]
    recovery=load(EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py","phase_v2533_prior-independent_audit")
    recovery.LIVE=OUT
    recovery.modules=mover.modules
    recovery.execute=mover.execute
    recovery.audit(output,key)
    tick=registered["native"]
    assert tick==3850
    prior=LIVE/key/"drive/vehicle"
    current=output/"vehicle"
    with np.load(prior/"NATIVE_TRACE.npz",allow_pickle=False) as a, np.load(
        current/"NATIVE_TRACE.npz",allow_pickle=False,
    ) as b:
        for name in ("qpos","qvel","ctrl","mocap_pos","mocap_quat","time"):
            assert np.array_equal(a[name][:tick],b[name][:tick]),name
    with gzip.open(prior/"SENSORS.json.gz","rt") as a,gzip.open(current/"SENSORS.json.gz","rt") as b:
        assert json.load(a)[:tick//5+1]==json.load(b)[:tick//5+1]
    rows=[json.loads(line) for line in (output/"MOVING_CERTIFICATES.jsonl").read_text().splitlines()]
    fallback=[row for row in rows if len(row.get("certificate",{}).get("speed_bank_trials",()))>1]
    applied=[row for row in fallback if row["certificate"]["admitted"]]
    assert applied and applied[0]["tick"]==tick
    normal=rows[-1]["normal_native"]
    data={"matched_live_prefix_native":tick,"additional_normal_native":normal-tick,
          "fallback_attempts":len(fallback),"fallback_accepts":len(applied),
          "first_applied_fallback":applied[0]}
    (output/"PREFIX_DELTA.json").write_text(json.dumps(data,indent=2,allow_nan=False)+"\n")
