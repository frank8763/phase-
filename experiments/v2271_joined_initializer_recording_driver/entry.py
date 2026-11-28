"""Explicit root/local module namespace before any dormant driver import."""
import os,runpy,sys
from pathlib import Path
R=Path(__file__).resolve().parents[2];C=Path(__file__).resolve().parent
assert os.environ.get('PHASE_REPO')==str(R) and os.sched_getaffinity(0)=={2}
sys.path[:0]=[str(C),str(R)]
import context
# The current context refuses here. No factory, model, numerical package or old
# owner is imported until a later complete independently qualified source.
authority,window,source=context.admission(context.read(context.O/'PILOT_TASK.json'))
session=context.load('V2271_driver_source_guard_session',C/'source_session.py')
lease=session.install(authority,window,source,context)
try:
    import cpu_policy
    cpu_policy.install()
    runpy.run_path(str(C/'driver.py'),run_name='__main__')
finally:
    session.restore(lease,context)
