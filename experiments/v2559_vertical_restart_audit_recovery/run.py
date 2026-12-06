"""Route the retained producer and the saved audit through isolated entry points."""
import hashlib
import os
import sys

from dispatch import EXP, HERE, OUT, PARENT, ROOT, load


def main():
    key,stage = sys.argv[1:]
    assert os.sched_getaffinity(0) == {2} and os.environ["PHASE_REPO"] == str(ROOT)
    assert os.stat("/proc/self/ns/net").st_ino != int(os.environ["PHASE_HOST_NET_INODE"])
    if stage == "capture":
        assert key == "horizontal-west-limit"
        producer = load(EXP/"v2557_vertical_receding_restart/run.py","vertical_restart_producer")
        producer.main()
        return
    audit = load(HERE/"audit.py","vertical_restart_recovered_audit")
    assert key == "horizontal-east-limit" and stage == "audit"
    base = load(EXP/"v2323_global_static_pair/dispatch.py")
    with base.locks():
        for name,expected in base.read(OUT/"SOURCE_READBACK.json")["files"].items():
            assert hashlib.sha256((ROOT/name).read_bytes()).hexdigest() == expected,name
        phase = key.replace("-","_")
        data = PARENT/phase/"drive"
        destination = OUT/phase/"drive"
        destination.mkdir(parents=True)
        audit.recover(data,phase,destination)


if __name__ == "__main__":
    main()
