"""Transport sealed holdout evidence and retain the independently read-back terminal bytes."""

import io
import json
import os
from pathlib import Path
import sys
import tarfile
from urllib.parse import urlencode

from registration import ROOT, RUNS, inputs, save
from experiments.v2872_confirmation_g2_d101_dynamic_rpccr.record import transport

ARCHIVE = "ROUND.tar.gz"
INDEX = "ROUND.INDEX.json"


def verify_bytes(archive, index_data, expected):
    index = json.loads(index_data)
    assert index["archive"] == ARCHIVE and len(archive) == index["bytes"]
    assert inputs.digest(archive) == index["sha256"]
    offset = 0
    for row in index["blocks"]:
        assert row["offset"] == offset and 0 < row["bytes"] <= 1024**2
        part = archive[offset:offset + row["bytes"]]
        assert len(part) == row["bytes"] and inputs.digest(part) == row["sha256"]
        offset += len(part)
    assert offset == len(archive)
    indexed = {item["name"]: item for item in index["members"]}
    assert set(indexed) == set(expected) and len(indexed) == len(index["members"])
    recovered = {}
    with tarfile.open(fileobj=io.BytesIO(archive), mode="r:gz") as package:
        for member in package:
            assert member.isfile() and member.name in indexed and member.name not in recovered
            assert member.size == indexed[member.name]["bytes"]
            raw = package.extractfile(member).read()
            assert inputs.digest(raw) == indexed[member.name]["sha256"] and raw == expected[member.name]
            recovered[member.name] = raw
    assert set(recovered) == set(expected)
    return index, recovered


def ensure_draft(record, tag, commit, path):
    api = record.transport.api
    if path.exists():
        identifier = inputs.read(path)["id"]
        draft = api(f"{record.API}/releases/{identifier}")
    else:
        attempted = path.with_name("DRAFT_ATTEMPT.json")
        drafts = []
        if attempted.exists():
            assert inputs.read(attempted)["tag"] == tag
            drafts = record.transport.run([
                str(record.transport.GH), "api", "--paginate", f"{record.API}/releases?per_page=100",
                "--jq", f'.[] | select(.draft and .tag_name == "{tag}") | .id',
            ], timeout=90).stdout.splitlines()
        else:
            save(attempted, {"tag": tag})
        assert len(drafts) <= 1
        if drafts:
            draft = api(f"{record.API}/releases/{int(drafts[0])}")
        else:
            draft = api(f"{record.API}/releases", value={
                "tag_name": tag, "target_commitish": commit, "name": tag,
                "body": "Phase V2852 blind confirmation evidence under the frozen protocol.",
                "draft": True, "make_latest": "false",
            })
        save(path, {"id": draft["id"]})
    assert draft["draft"] is True and draft["published_at"] is None and draft["tag_name"] == tag
    assert draft["target_commitish"] == commit
    return draft


def seal(scope, tag):
    assert os.sched_getaffinity(0) == {5}
    base, record = transport()
    exit = inputs.read(scope / "QUEUE_EXIT")
    result = scope / "drive/RESULT.json"
    if not result.is_file():
        result = scope / "drive/FAILURE.json"
    assert result.is_file()
    relative = str(result.relative_to(ROOT))
    claim = inputs.read(scope / "QUEUE.once")
    assert claim["assignment_id"] == exit["assignment_id"]
    output = scope / "ESCROW"
    output.mkdir(exist_ok=True)
    receipt_path = output / "REMOTE_CLOSURE.json"
    assert not receipt_path.exists()
    with base.locks():
        initial = record.members(scope)
        excluded = str(output.relative_to(ROOT)) + "/"
        payload = {name: data for name, data in initial.items() if not name.startswith(excluded)}
        record.transport.ARCHIVE = ARCHIVE
        archive, index = record.transport.package(payload)
        frozen = inputs.read(scope / "SOURCE_READBACK.json")
        draft = ensure_draft(record, tag, frozen["git"]["commit"], output / "DRAFT.json")
        token = record.transport.run([str(record.transport.GH), "auth", "token"]).stdout.decode().strip()
        back, uploaded = {}, []
        for name, raw in ((ARCHIVE, archive), (INDEX, index)):
            local = output / name
            if local.exists():
                assert local.read_bytes() == raw
            else:
                with local.open("xb") as stream:
                    stream.write(raw)
            existing = [item for item in draft["assets"] if item["name"] == name]
            if existing:
                asset, = existing
            else:
                url = draft["upload_url"].split("{", 1)[0] + "?" + urlencode({"name": name})
                asset = json.loads(record.asset_transfer(url, source=local))
            assert asset["size"] == len(raw) and asset["name"] == name
            back[name] = record.get_bytes(asset, token, raw)
            uploaded.append((local, raw))
        manifest, members = verify_bytes(back[ARCHIVE], back[INDEX], payload)
        verified = output / "TERMINAL_READBACK.json"
        if verified.exists():
            assert verified.read_bytes() == members[relative]
        else:
            with verified.open("xb") as stream:
                stream.write(members[relative])
        save(receipt_path, {"assignment_id": claim["assignment_id"], "release_id": draft["id"], "draft": True,
            "terminal_sha256": inputs.digest(members[relative]), "archive_sha256": manifest["sha256"],
            "index_sha256": inputs.digest(back[INDEX]), "verified_members": len(members),
            "verified_blocks": len(manifest["blocks"])})
        for local, raw in uploaded:
            assert local.read_bytes() == raw
            local.unlink()


if __name__ == "__main__":
    scope = Path(sys.argv[1]).resolve()
    assert scope.parent == RUNS and scope.name.startswith("v2905_confirmation_heldout_arm_")
    seal(scope, sys.argv[2])
