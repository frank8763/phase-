"""Run the two remote-bound second A transfer arms once each."""
from datetime import datetime, timezone
import importlib.util
import os
from pathlib import Path
import time


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
EXP = ROOT / "experiments"
RUNS = ROOT / "runs"
OUT = RUNS / "v2443_second_a_paired_navigation"
PARENT = RUNS / "v2441_second_a_active_observation"
REFERENCE = RUNS / "v2362_crossing_a_second_visible_reference"
SCREEN = RUNS / "v2442_second_a_transfer_screen"
WAVE = "phase-v2443-second-a-paired-navigation"
ARMS = ("stationary", "active")
CASE = "visible_crossing_A"


def load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def sources(base, helper, verify):
    record = base.record
    receipt = helper.receipt("phase-v2442-second-a-transfer-screen-readout")
    result, manifest = SCREEN / "drive/RESULT.json", SCREEN / "SOURCE_READBACK.json"
    for path in (result, manifest):
        verify.bound_git(base, path, receipt)
    assert any(action["admitted"] and action["pulse_native"] == 3400
               for arm in base.read(result)["cases"] for row in arm["rows"]
               if row["native_tick"] == 3000 for action in row["actions"])
    frozen = dict(base.read(manifest)["files"])
    assert all(verify.digest(record, ROOT / path) == digest for path, digest in frozen.items())
    indexer = load(EXP / "v2434_b_factorial_certificate/dispatch.py")
    token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
    paths = [result, manifest, receipt]
    for scope, leaf, tag in ((REFERENCE, "REFERENCE", "phase-v2362-crossing-a-second-visible-reference"),
                             (PARENT, "PEEK", "phase-v2441-second-a-active-observation-capture")):
        anchor = helper.receipt(tag)
        index = indexer.indexed_members(base, anchor, token)
        for file in ("INITIAL_STATE.npz", "CONTACTS.json.gz"):
            path = scope / CASE / leaf / "drive/vehicle" / file
            relative = str(path.relative_to(ROOT))
            assert verify.digest(record, path) == index[relative]
            assert frozen.setdefault(relative, index[relative]) == index[relative]
        paths.append(anchor)
    original = RUNS / "v2420_a_active_observation_admission/drive/RESULT.json"
    original_receipt = helper.receipt("phase-v2420-a-active-observation-admission-readout")
    verify.bound_git(base, original, original_receipt)
    initial = next(row["requests"] for row in base.read(original)["cases"] if row["source"] == REFERENCE.name)
    assert initial["0"]["passed"] and initial["250"]["passed"] and not initial["500"]["passed"]
    return frozen, [*paths, original, original_receipt], initial


def main():
    assert os.sched_getaffinity(0) == {5}
    os.chdir(ROOT)
    deadline = time.monotonic()+2640
    load(EXP / "v2417_a_uncertainty_attribution/dispatch.py").verify_closed(SCREEN)
    helper = load(EXP / "v2371_b_shifted_phase_pairs/dispatch.py")
    base = helper.load(EXP / "v2323_global_static_pair/dispatch.py")
    helper.OUT, helper.HERE, helper.WAVE = OUT, HERE, WAVE
    bind = helper.load(EXP / "v2397_vertical_source_continuation/dispatch.py")
    prior = load(EXP / "v2439_a_causal_paired_navigation/dispatch.py")
    api = base.transport_api

    def describe(route, *, value=None):
        if route == f"{base.record.API}/releases":
            value["body"] = "Phase second A prospective matched development transfer."
        return api(route, value=value)

    base.transport_api = describe
    record = base.record
    record.transport.api = base.transport_api
    inherited, anchors, initial = sources(base, helper, bind)
    code = [HERE / name for name in ("PROTOCOL.md", "run.py", "dispatch.py", "audit.py")]
    code.extend(EXP / name for name in (
        "v2439_a_causal_paired_navigation/run.py", "v2439_a_causal_paired_navigation/dispatch.py",
        "v2437_a_causal_full_ray_history/screen.py", "v2421_a_active_view_capture/audit.py",
        "v2352_online_entry_trace_validation/screen.py"))
    once = OUT / "QUEUE.once"
    gate, saved = ROOT / "REVIEW_PENDING", OUT / "PRIOR_REVIEW_GATE"
    state = {arm: {"classification": "unexecuted"} for arm in ARMS}
    receipts = []
    with base.locks():
        with once.open("x") as stream:
            stream.write(datetime.now(timezone.utc).isoformat()+"\n")
        assert gate.read_text().startswith("V2332 alternate dynamic phase closed")
        gate.rename(saved)
    try:
        for arm in ARMS:
            if time.monotonic()+1020 > deadline:
                break
            directory = OUT / arm
            directory.mkdir()
            raw = []
            for name in ("CANDIDATE_TASKS.json", "PREFLIGHT.json"):
                path = directory / name
                original = PARENT / name
                assert inherited[str(original.relative_to(ROOT))] == bind.digest(record, original)
                record.save(path, original.read_bytes())
                raw.append(path)
            certificate = directory / "INITIAL_CERTIFICATE.json"
            record.save(certificate, record.transport.encoded(initial["250" if arm == "active" else "0"]["proof"]))
            source = [*code, *anchors, *raw, certificate, once]
            proof = directory / "SOURCE_READBACK.json"
            with base.locks():
                record.sync(source, f"Freeze second A prospective navigation for the {arm} arm")
                observed = record.readback(source)
                files = dict(inherited)
                for path, digest in observed["files"].items():
                    assert files.setdefault(path, digest) == digest, path
                record.save(proof, record.transport.encoded({"commit": observed["commit"], "files": files}))
            receipts.extend(prior.archive_arm(base, helper, bind, arm, directory, [*source, proof], state[arm], deadline))
    finally:
        with base.locks():
            assert not gate.exists()
            saved.rename(gate)
        record.save(OUT / "ASSIGNMENTS.json", record.transport.encoded(state))
    summary = OUT / "SUMMARY"
    record.save(summary / "drive/RESULT.json", record.transport.encoded({"arms": state, "new_formal_tasks": 0}))
    helper.publish(base, "summary", summary, [OUT / "ASSIGNMENTS.json", OUT / "OWNED_CHILD", once, *receipts])


if __name__ == "__main__":
    try:
        main()
    except BaseException:
        (OUT / "QUEUE_EXIT").write_text("1\n")
        raise
    else:
        (OUT / "QUEUE_EXIT").write_text("0\n")
