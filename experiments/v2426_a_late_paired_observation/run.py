"""Run one frozen A observation prefix and the same certified late move."""
import importlib.util
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
WAVE = RUNS / "v2426_a_late_paired_observation"
REFERENCE = RUNS / "v2356_crossing_a_visible_reference"
CASE = "visible_crossing_A"
STOP, EARLY, LATE, TRIGGER, INTERVAL = 2200, 250, 750, 2750, 250


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name,path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


dense = load(EXP/"v2390_dense_causal_prospective/run.py")
ref, base = dense.ref, dense.base
OUT = None


def scoped(arm):
    global OUT
    assert arm in ("stationary","active")
    OUT = WAVE/arm
    dense.entry.OUT = OUT


def execute(vehicle, gate, output, task, audit=None):
    assert OUT is not None and task["task_id"] == CASE and task["stop_native"] == STOP
    first = EARLY if OUT.name=="active" else 0
    expected = ref.read(OUT/"REGISTERED_CERTIFICATES.json")
    speed = dense.online.rules.SPEED
    with (output/"ACTIVE_OBSERVATION.jsonl").open("x",buffering=1) as journal:
        fault = None

        def log(kind,tick,proof,used):
            row={"action":kind,"native":tick,"certificate":proof,"used":used,"tracking_fault":fault}
            journal.write(json.dumps(row,allow_nan=False)+"\n")

        def scan():
            nonlocal fault
            rows=vehicle.sensor_rows
            packet=rows[-1] if rows and rows[-1]["native_tick"]==vehicle.count else vehicle.scan()
            if fault is None:
                try:
                    gate.observe(packet)
                except (ValueError,RuntimeError,AssertionError) as err:
                    fault = f"{type(err).__name__}: {err}"
            return packet

        def certify(pulse):
            packet=scan()
            if fault is not None:
                return None
            dense.online.branch.PULSE=pulse
            proof,poses,low,high=dense.base_certificate(gate,base.current_origin(vehicle),packet["time"])
            assert len(poses)==pulse+STOP+1 and proof["stop_native"]==STOP
            return vehicle.count,proof,poses,low,high

        def run_span(end, command, reserve):
            stamp,proof,poses,lo,hi=reserve
            begin=vehicle.count
            assert stamp<=begin<end<=stamp+len(poses)-1
            if audit is not None:
                audit(begin,end,stamp,proof,poses,lo,hi)
            while vehicle.count<end:
                if vehicle.count%5==0:
                    scan()
                vehicle.step(command,0.,False)

        reserved=certify(first)
        assert reserved is not None and reserved[1]["admitted"] and reserved[1]==expected["initial"]
        log("INITIAL",0,reserved[1],True)
        reserve_origin=first
        run_span(INTERVAL,speed if first else 0.,reserved)
        for tick in range(INTERVAL,TRIGGER+1,INTERVAL):
            assert vehicle.count==tick
            current=certify(0)
            used = current is not None and current[1]["admitted"]
            log("HOLD",tick,current[1] if current else None,used)
            if not used:
                run_span(reserve_origin+STOP,0.,reserved)
                return reserve_origin,"OBSERVATION_RENEWAL_REFUSED"
            reserved,reserve_origin=current,tick
            if tick < TRIGGER:
                run_span(tick+INTERVAL,0.,reserved)

        current=certify(LATE)
        used=current is not None and current[1]["admitted"] and current[1]==expected["late"]
        log("LATE",TRIGGER,current[1] if current else None,used)
        if not used:
            run_span(TRIGGER+STOP,0.,reserved)
            return TRIGGER,"LATE_SENSING_REQUEST_NOT_ADMITTED"
        run_span(TRIGGER+LATE,speed,current)
        run_span(TRIGGER+LATE+STOP,0.,current)
        return TRIGGER+LATE,"LATE_OBSERVATION_COMPLETED"


def main():
    arm, operation = sys.argv[1:]
    assert operation == "capture"
    scoped(arm)
    base.HERE,base.OUT=HERE,OUT
    base.SCOPE=OUT/CASE/"PEEK/drive"
    base.TASKS=OUT/"CANDIDATE_TASKS.json"
    base.SCORER.CROSSINGS=REFERENCE
    base.Gate,base.execute=dense.Gate,execute
    base.main()


if __name__=="__main__":
    main()
