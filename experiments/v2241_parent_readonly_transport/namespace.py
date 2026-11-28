"""Reuse original Phase isolation with all persistent mounts readonly."""
import importlib.util
from pathlib import Path
R=Path(__file__).resolve().parents[2]
def command(script):
    script=Path(script).resolve();assert script.is_relative_to(R/'experiments')and script.is_file()
    spec=importlib.util.spec_from_file_location('V2241_original_Phase_namespace',R/'tools/isolate.py')
    original=importlib.util.module_from_spec(spec);spec.loader.exec_module(original)
    cmd=original.command(script,writable=False)
    i=cmd.index('--tmpfs');assert cmd[i+1]=='/home'
    j=next(i for i in range(len(cmd)-1)if cmd[i:i+2]==['--tmpfs','/tmp']);cmd[j:j]=['--size',str(2*1024**2)]
    j=cmd.index('--chdir');cmd[j:j]=['--size',str(2*1024**2),'--tmpfs','/dev/shm']
    for name,value in [('HOME','/tmp'),('MUJOCO_GL','osmesa')]:
        j=next(i for i in range(len(cmd)-2)if cmd[i:i+2]==['--setenv',name]);cmd[j+2]=value
    assert '--bind'not in cmd and '--unshare-all'in cmd and '--die-with-parent'in cmd
    return cmd
