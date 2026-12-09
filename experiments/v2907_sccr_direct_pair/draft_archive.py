"""Independently verify one V2907 arm's draft archive on Phase CPU5."""

import ast
import json
import os
from pathlib import Path
import subprocess
import sys
from time import time_ns


ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))

from experiments.v2907_sccr_direct_pair.actor_binding import verified_bytes
from experiments.v2907_sccr_direct_pair.capture import ACTIVE_CACHE_BYTES, HELDOUT, RUNS, inputs
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport


SOURCE = ROOT / "experiments/v2905_confirmation_heldout/escrow.py"


def bind(base, record, scope, files):
    """Reuse the sealed readback logic with a V2907 archive identity."""
    syntax = ast.parse(verified_bytes(SOURCE, files), filename=str(SOURCE))
    description, = [node for node in ast.walk(syntax) if isinstance(node, ast.Constant)
                    and node.value == "Phase V2852 blind confirmation evidence under the frozen protocol."]
    description.value = "Phase V2907 paired simulated-vehicle evidence under its registered protocol."
    namespace = {"__name__": "v2907_draft_escrow", "__file__": str(SOURCE)}
    sys.path.insert(0, str(SOURCE.parent))
    try:
        exec(compile(syntax, str(SOURCE), "exec"), namespace)
    finally:
        sys.path.pop(0)
    inherited_read = record.get_bytes

    def read_asset(asset, credential, expected):
        if asset["size"] < 4 * 1024**2:
            return inherited_read(asset, credential, expected)
        if asset["size"] != len(expected) or asset["size"] > ACTIVE_CACHE_BYTES:
            raise ValueError("V2907 archive asset exceeds the bounded complete download")
        url = f"https://api.github.com/{record.API}/releases/assets/{asset['id']}?phase_read={time_ns()}"
        config = ("header = " + json.dumps("Authorization: Bearer " + credential) + "\n").encode()
        for _ in range(3):
            try:
                received = subprocess.run(
                    ["curl", "--fail", "--silent", "--location", "--ipv4", "--http1.1", "--max-time", "55",
                     "--max-filesize", str(len(expected)), "--config", "-", "-H", "Accept: application/octet-stream",
                     "--url", url], input=config, capture_output=True, timeout=57)
            except subprocess.TimeoutExpired:
                continue
            digest = asset.get("digest")
            if (received.returncode == 0 and received.stdout == expected
                    and (not digest or digest == "sha256:" + inputs.digest(received.stdout))):
                return received.stdout
        raise OSError("Could not independently verify the complete V2907 draft asset")

    def members(candidate):
        assert candidate == scope
        rows, size = {}, 0
        for folder, dirs, files in os.walk(candidate, followlinks=False):
            base = Path(folder)
            for name in dirs[:]:
                path = base / name
                if path.is_symlink():
                    assert path.relative_to(scope).parts == ("drive", "vehicle", "paired", "assets", "meshes_fixed")
                    target = "/home/linghu/catkin_ws/src/mk-mini/training/assets/mkmini_real/meshes_fixed"
                    assert os.readlink(path) == target
                    rows["SOURCE_ALIAS_TEXTS/" + str(path.relative_to(ROOT))] = target.encode()
                    dirs.remove(name)
                elif name in {"cache", "ESCROW"}:
                    dirs.remove(name)
            for filename in files:
                path = base / filename
                assert path.is_file() and not path.is_symlink()
                size += path.stat().st_size
                if size > ACTIVE_CACHE_BYTES:
                    raise ValueError("V2907 arm evidence exceeded its archive limit")
                rows[str(path.relative_to(ROOT))] = path.read_bytes()
        return rows

    record.get_bytes = read_asset
    record.members = members
    namespace["transport"] = lambda: (base, record)
    return namespace["seal"]


def main(scope, unit):
    assert os.sched_getaffinity(0) == {5}
    assert scope.parent == RUNS and scope.name.startswith("v2907_sccr_direct_pair_arm_")
    assert inputs.read(scope / "QUEUE.once")["unit"] == unit
    assert inputs.read(HELDOUT / "STATUS.json")["status"] == "FINAL_RESULT_READY"
    files = inputs.read(scope / "SOURCE_READBACK.json")["files"]
    base, record = transport()
    bind(base, record, scope, files)(scope, unit)


if __name__ == "__main__":
    main(Path(sys.argv[1]).resolve(), sys.argv[2])
