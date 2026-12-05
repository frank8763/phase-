"""Use the original governed observation policy on the second A source."""
import json
import os
import sys

from dispatch import CASE, EXP, HERE, OUT, REFERENCE, ROOT, load


observer = load(EXP / "v2421_a_active_view_capture/run.py")
observer.OUT, observer.HERE = OUT, HERE
observer.REFERENCE, observer.OBSERVE_THROUGH = REFERENCE, 4000
base, ref, dense, STOP, execute = observer.base, observer.ref, observer.dense, observer.STOP, observer.execute


def main():
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    case, stage = sys.argv[1:]
    assert case == "second"
    for path, digest in ref.read(OUT / "SOURCE_READBACK.json")["files"].items():
        assert dense.online.branch.sha(ROOT / path) == digest, path
    dense.entry.OUT = OUT
    if stage == "preflight":
        original = load(EXP / "v2420_a_active_observation_admission/screen.py")
        previous = load(EXP / "v2414_a_observation_first_dense/screen.py")
        exact = load(EXP / "v2385_shifted_certificates_attribution/screen.py")
        owner = load(EXP / "v2323_global_static_pair/dispatch.py")
        with owner.locks():
            attempt = original.check(dense, previous, exact, REFERENCE.name, 250)["requests"]["250"]
        assert attempt["proof"] == ref.read(OUT / "INITIAL_CERTIFICATE.json") and attempt["passed"]
        dense.online.branch.write(OUT / "REHEARSAL_RESULT.json", {
            "passed": True, "initial_certificate": attempt["proof"], "new_physical_steps": 0,
        })
        return
    assert stage == "capture"
    proof = ref.read(OUT / "ADMISSION_READBACK.json")
    assert dense.online.branch.sha(OUT / "REHEARSAL_RESULT.json") == proof["rehearsal_sha256"]
    observer.main()


if __name__ == "__main__":
    main()
