"""Start one bounded reference certificate diagnostic after remote closure."""
from datetime import datetime, timezone
import importlib.util
import json
import os
from pathlib import Path
import subprocess
import time

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / "runs/v2337_dynamic_reference_certificates"
RUNS = ROOT / "runs"
TAG = "phase-v2337-dynamic-reference-certificates-20261206"
UNIT = "phase-v2337-reference-certificate-screen"


def read(path):
    return json.loads(path.read_text())


def receipt(tag):
    return RUNS / f"{tag}-transport/REMOTE_CLOSURE.json"


def wait_for_readout():
    path = receipt("phase-v2336-matched-dynamic-axis-memory-20261206")
    for _ in range(220):
        if path.is_file():
            return path
        if subprocess.run(["systemctl", "--user", "is-active", "--quiet", "phase-v2336-matched-readout.service",
                           "phase-v2336-matched-readout-recovery.service"]).returncode:
            raise RuntimeError("The matched phase readout stopped without remote closure")
        time.sleep(15)
    raise TimeoutError("The matched phase readout did not close in the bounded wait")


def run_screen(base):
    env = [*base.service_environment()[:-1], str(HERE / "screen.py")]
    subprocess.run([str(ROOT / "experiments/phase_cpu_partition/launch.sh"), "2", UNIT, "180s", *env], check=True)
    ctl = ["systemctl", "--user"]
    pid = subprocess.check_output(ctl + ["show", UNIT, "-p", "MainPID", "--value"], text=True).strip()
    stat = Path(f"/proc/{pid}/stat")
    if pid.isdecimal() and stat.is_file():
        start = stat.read_text().rsplit(")", 1)[1].split()[19]
        boot = Path("/proc/sys/kernel/random/boot_id").read_text().strip()
        (OUT / "OWNED_CHILD").write_text(f"{UNIT} {pid} {start} {boot}\n")
    while subprocess.run(ctl + ["is-active", "--quiet", UNIT]).returncode == 0:
        time.sleep(2)
    with (OUT / "SERVICE.console").open("x") as stream:
        subprocess.run(["journalctl", "--user", "-u", UNIT, "--no-pager", "-o", "cat"], stdout=stream, check=True)


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    matched = wait_for_readout()
    references = [receipt("phase-v2299-visible-crossing-b-20261205"),
                  receipt("phase-v2332-visible-b-alt-reference-20261206")]
    assert all(read(path)["verified_members"] > 0 for path in (matched, *references))
    scope = OUT / "drive"
    scope.mkdir(exist_ok=False)
    with (OUT / "QUEUE.once").open("x") as stream:
        stream.write(datetime.now(timezone.utc).isoformat() + "\n")

    spec = importlib.util.spec_from_file_location(
        "phase_v2337_transport", ROOT / "experiments/v2323_global_static_pair/dispatch.py")
    base = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(base)
    record = base.record
    source = [HERE / name for name in ("PROTOCOL.md", "screen.py", "dispatch.py")]
    source += references + [matched]
    source += sorted(OUT.glob("WAIT_BEFORE_CLOSURE*"))
    proof = OUT / "SOURCE_READBACK.json"
    with base.locks():
        record.transport.api = base.transport_api
        record.sync(source, "Freeze the causal certificate test on both actual reference routes")
        record.save(proof, record.transport.encoded(record.readback(source)))
    review_gate = ROOT / "REVIEW_PENDING"
    saved_gate = OUT / "PRIOR_REVIEW_GATE"
    with base.locks():
        assert review_gate.read_text().startswith("V2332 alternate dynamic phase closed")
        review_gate.rename(saved_gate)
    try:
        run_screen(base)
    finally:
        with base.locks():
            assert not review_gate.exists()
            saved_gate.rename(review_gate)

    result = scope / "RESULT.json"
    failed = not result.is_file()
    if failed:
        result = scope / "FAILURE.json"
        record.save(result, record.transport.encoded({"stage": "REFERENCE_CERTIFICATE_SCREEN",
                                                     "new_physical_steps": 0, "new_formal_trials": 0}))
    extras = [*source, proof, OUT / "SERVICE.console"]

    def scoped(route, *, value=None):
        if route == f"{record.API}/releases":
            value["body"] = "Causal full-stop certificate diagnosis on two archived vehicle references."
        return base.transport_api(route, value=value)

    with base.locks():
        record.sync([result, *extras], "Record causal certificate results at fixed points of both reference routes")
        record.transport.api = scoped
        record.archive(OUT, TAG, extra=extras)
    if failed:
        raise RuntimeError("The bounded certificate screen failed; its console has been archived")


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
