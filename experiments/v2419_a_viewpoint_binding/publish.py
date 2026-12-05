"""Verify the actual geometry inputs and archive the corrected viewpoint screen."""
import importlib.util
import os
from pathlib import Path
import subprocess

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RUNS = ROOT / "runs"
EXP = ROOT / "experiments"
OUT = RUNS / "v2419_a_viewpoint_binding"
PRIOR = RUNS / "v2418_a_viewpoint_screen"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    obj = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(obj)
    return obj


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    closure = load(EXP / "v2417_a_uncertainty_attribution/dispatch.py")
    closure.verify_closed(OUT)
    assert (PRIOR / "QUEUE_EXIT").read_text().strip() == "1"
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    transport = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    transport.OUT, transport.HERE, transport.WAVE = OUT, HERE, "phase-v2419-a-viewpoint-binding"
    transport.configure(base, helper)
    record = base.record
    record.transport.api = base.transport_api
    tag = helper.receipt("phase-v2414-a-observation-first-readout")
    prior_source = RUNS / "v2414_a_observation_first_dense/SOURCE_READBACK.json"
    transport.bound_git(base, prior_source, tag)
    for name, expected in base.read(prior_source)["files"].items():
        assert transport.digest(record, ROOT / name) == expected, name
    old_console = OUT / "V2418_FAILURE.console"
    with old_console.open("x") as f:
        subprocess.run(["journalctl", "--user", "-u", "phase-v2418-a-viewpoint-geometry",
                       "--no-pager", "-o", "cat"], stdout=f, check=True)
    files = [HERE / name for name in ("PROTOCOL.md", "screen.py", "publish.py")]
    files += [EXP / "v2418_a_viewpoint_screen" / name for name in ("PROTOCOL.md", "screen.py")]
    files += [PRIOR / name for name in ("QUEUE.once", "QUEUE_EXIT", "OWNED_CHILD")]
    helper.publish(base, "readout", OUT, [*files, prior_source, tag, old_console])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "PUBLISH_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "PUBLISH_EXIT").write_text("0\n")
