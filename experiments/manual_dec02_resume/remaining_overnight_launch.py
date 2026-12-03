"""Start the Dec 3 remaining-task continuation in a bounded Phase service."""
import json
import os
from pathlib import Path
import subprocess
import sys

R = Path(__file__).resolve().parents[2]
OUT = R / "runs/manual_dec04_final_three"
MANIFEST = json.loads((OUT / "SOURCE_VIEW.json").read_bytes())


def command(arguments):
    cmd = ["bwrap", "--bind", "/", "/", "--dev", "/dev"]
    overlay = dict(MANIFEST["overlay"])
    overlay.update({name: {"physical": physical} for name, physical in MANIFEST["replacement"].items()})
    for name, row in overlay.items():
        physical = R / row["physical"]
        if not physical.is_file():
            raise FileNotFoundError(str(physical))
        cmd.extend(["--ro-bind", str(physical), str(R / name)])
    env = {
        "PHASE_DEC02_REPAIR_VIEW": "1",
        "PHASE_REMAINING_OVERNIGHT": "1",
        "PHASE_REMAINING_START_CUTOFF": str(json.loads((OUT / "AUTHORIZATION.json").read_bytes())["new_vehicle_cutoff_unix"]),
        "PHASE_REMAINING_CLOSE": str(json.loads((OUT / "AUTHORIZATION.json").read_bytes())["latest_close_unix"]),
    }
    return [*cmd,
            "--setenv", "PHASE_DEC02_REPAIR_VIEW", "1",
            "--setenv", "PHASE_REMAINING_OVERNIGHT", "1",
            "--setenv", "PHASE_REMAINING_START_CUTOFF", env["PHASE_REMAINING_START_CUTOFF"],
            "--setenv", "PHASE_REMAINING_CLOSE", env["PHASE_REMAINING_CLOSE"],
            "--chdir", str(R), "--", sys.executable, "-B", *arguments]


def launch():
    auth = json.loads((OUT / "AUTHORIZATION.json").read_bytes())
    remaining = int(auth["latest_close_unix"] - __import__("time").time())
    if remaining < 5410:
        raise RuntimeError("NEW_OVERNIGHT_WINDOW_TOO_SHORT")
    unit = "phase-dec02-batch.service"
    args = ["systemd-run", "--user", "--no-block", "--collect", "--unit=" + unit,
            "--property=Type=exec", "--property=KillMode=mixed",
            "--property=TimeoutStopSec=30s", "--property=RuntimeMaxSec=" + str(remaining),
            "--property=CPUAffinity=5", "--property=Nice=19", "--property=MemoryMax=8G",
            "--property=MemorySwapMax=0", "--property=WorkingDirectory=" + str(R),
            "--property=StandardOutput=append:" + str(OUT / "SERVICE_CONSOLE.bin"),
            "--property=StandardError=inherit"]
    values = {
        "PYTHONDONTWRITEBYTECODE": "1", "OMP_NUM_THREADS": "1", "OPENBLAS_NUM_THREADS": "1",
        "MKL_NUM_THREADS": "1", "NUMEXPR_NUM_THREADS": "1", "CUDA_VISIBLE_DEVICES": "",
        "MUJOCO_GL": "osmesa", "JAX_ENABLE_X64": "1", "JAX_PLATFORMS": "cpu",
        "JAX_ENABLE_COMPILATION_CACHE": "false", "PHASE_REMAINING_OVERNIGHT": "1",
        "PHASE_REMAINING_START_CUTOFF": str(auth["new_vehicle_cutoff_unix"]),
        "PHASE_REMAINING_CLOSE": str(auth["latest_close_unix"]),
    }
    args.extend("--setenv=" + key + "=" + value for key, value in values.items())
    child = ["/usr/bin/aa-exec", "-p", "chatgpt", "--", *command(["-m", "experiments.manual_dec02_resume.remaining_overnight", "run"])]
    subprocess.run([*args, *child], cwd=R, check=True, timeout=20)


if __name__ == "__main__":
    launch()
