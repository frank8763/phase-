"""Independently reconstruct the moving arm and match its original prefix."""
from pathlib import Path
import sys

from dispatch import EXP,OUT,load
from refresh import bind,mover


if __name__=="__main__":
    output,key = Path(sys.argv[1]),sys.argv[2]
    check_pair=bind(key)
    recovery=load(EXP/"v2533_heldout_dynamic_reference_audit_recovery/run.py")
    recovery.LIVE=OUT
    recovery.modules=mover.modules
    recovery.execute=mover.execute
    recovery.audit(output,key)
    driver,*_=mover.modules()
    check_pair(output,driver)
