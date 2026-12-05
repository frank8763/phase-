"""Close the extended-wait geometry and run the original-risk attribution."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import subprocess
import time

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2417_a_uncertainty_attribution"
GEOMETRY = RUNS / "v2416_a_extended_wait_geometry"
A_SCREEN = RUNS / "v2414_a_observation_first_dense"
WAVE = "phase-v2417-a-uncertainty"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def verify_closed(scope):
    assert (scope / "QUEUE_EXIT").read_text().strip() == "0"
    current = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
    for line in (scope / "OWNED_CHILD").read_text().splitlines():
        unit, pid, ticks, boot = line.split()
        path = Path("/proc") / pid / "stat"
        if path.is_file():
            assert boot != current or path.read_text().rsplit(")",1)[1].split()[19] != ticks, unit


def main():
    assert os.sched_getaffinity(0)=={5}
    os.chdir(ROOT)
    for scope in (GEOMETRY,A_SCREEN,RUNS/"v2415_static_tracking_attribution"):
        verify_closed(scope)
    helper = load(EXP/"v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP/"v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP/"v2397_vertical_source_continuation/dispatch.py")
    transport.OUT,transport.HERE,transport.WAVE=OUT,HERE,WAVE
    transport.configure(base,helper)
    record=base.record
    record.transport.api=base.transport_api
    prior_receipt=helper.receipt("phase-v2414-a-observation-first-readout")
    prior_result=A_SCREEN/"drive/RESULT.json"
    prior_source=A_SCREEN/"SOURCE_READBACK.json"
    transport.bound_git(base,prior_result,prior_receipt)
    transport.bound_git(base,prior_source,prior_receipt)
    inherited=base.read(prior_source)["files"]
    for name, sha in inherited.items():
        assert transport.digest(record,ROOT/name)==sha,name
    geometric=GEOMETRY/"drive/RESULT.json"
    geo=base.read(geometric)
    assert all(not row["new_reference_eligible"] for row in geo["cases"])
    for row in geo["cases"]:
        member=f'runs/{row["source"]}/visible_crossing_A/REFERENCE/drive/vehicle/NATIVE_TRACE.npz'
        assert inherited[member]==row["source_trajectory_sha256"]
    extra=[EXP/"v2416_a_extended_wait_geometry"/name for name in ("PROTOCOL.md","screen.py")]
    extra += [GEOMETRY / name for name in ("QUEUE.once","QUEUE_EXIT","OWNED_CHILD")]
    geo_receipt=helper.publish(base,"wait-geometry",GEOMETRY,[*extra,prior_receipt,prior_source])
    transport.bound_git(base,geometric,geo_receipt)
    with (OUT/"QUEUE.once").open("x") as f:
        f.write(datetime.now(timezone.utc).isoformat()+"\n")
    sources=[HERE/name for name in ("PROTOCOL.md","screen.py","dispatch.py")]
    sources += [geometric,geo_receipt,prior_result,prior_receipt,prior_source]
    freeze=OUT/"SOURCE_READBACK.json"
    gate,saved=ROOT/"REVIEW_PENDING",OUT/"PRIOR_REVIEW_GATE"
    with base.locks():
        record.sync(sources,"Freeze A actor-uncertainty attribution on two actual held roots")
        anchored=record.readback(sources)
        for name,sha in anchored["files"].items():
            assert inherited.setdefault(name,sha)==sha,name
        record.save(freeze,record.transport.encoded({"commit":anchored["commit"],"files":inherited}))
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    unit=WAVE+"-compute"
    try:
        command=[*base.service_environment()[:-1],str(HERE/"screen.py")]
        subprocess.run([str(EXP/"phase_cpu_partition/launch.sh"),"2",unit,"180s",*command],check=True)
        ctl=["systemctl","--user"]
        pid=subprocess.check_output([*ctl,"show",unit,"-p","MainPID","--value"],text=True).strip()
        path=Path("/proc")/pid/"stat"
        if pid.isdecimal() and path.is_file():
            ticks=path.read_text().rsplit(")",1)[1].split()[19]
            boot=Path("/proc/sys/kernel/random/boot_id").read_text().strip()
            (OUT/"OWNED_CHILD").write_text(f"{unit} {pid} {ticks} {boot}\n")
        while subprocess.run([*ctl,"is-active","--quiet",unit]).returncode==0:
            time.sleep(2)
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
    console=OUT/"compute.console"
    with console.open("x") as f:
        subprocess.run(["journalctl","--user","-u",unit,"-o","cat","--no-pager"],stdout=f,check=True)
    payload=[*sources,freeze,console,OUT/"QUEUE.once"]
    if (OUT/"OWNED_CHILD").is_file():
        payload.append(OUT/"OWNED_CHILD")
    helper.publish(base,"readout",OUT,payload)
    assert (OUT/"drive/RESULT.json").is_file()


if __name__=="__main__":
    try:
        main()
    except BaseException:
        (OUT/"QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT/"QUEUE_EXIT").write_text("0\n")
