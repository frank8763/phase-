"""Finish a committed assignment's original publication without a second push."""
import sys
import time
from pathlib import Path

from experiments.manual_dec01_memory import night
from experiments.manual_dec02_monitor.finish_parts import run as finish_parts
from experiments.manual_four_lane import publish as transport
from experiments.manual_four_lane.publish_initializer_inputs import enc, save
from experiments.v2334_four_lane_io.entry_support import Group


def finish(owner, commit):
    out = owner/'formal_sync'
    proof_path = owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
    if proof_path.exists():
        return night.read(proof_path)
    Group().close()
    once = night.read(out/'PUBLICATION_ONCE.json')
    assert time.time() < once['deadline_unix']
    outcome = night.read(owner/'AFTERNOON_FORMAL_RESULT.json')
    assert outcome['completion_sha256'] == night.sha(owner/'COMPLETION.json')
    assert transport.run(['git','rev-parse',commit+'^']).stdout.decode().strip() == once['parent']
    assert transport.run(['git','show',commit+':'+str((owner/'AFTERNOON_FORMAL_RESULT.json').relative_to(night.R))]).stdout == (owner/'AFTERNOON_FORMAL_RESULT.json').read_bytes()
    repo = 'repos/'+transport.REPO
    base_api = transport.api

    def api(route, *, value=None):
        if value is not None:
            return base_api(route,value=value)
        separator = '&' if '?' in route else '?'
        return transport.readonly(lambda:base_api(route+separator+'phase_read='+str(time.time_ns())), [])

    transport.api = api
    try:
        assert api(repo+'/git/commits/'+commit)['sha']==commit
        meta = out/'RELEASE_RESPONSE.json'
        if not meta.is_file():
            absence = transport.run([str(transport.GH),'api',repo+'/releases/tags/'+once['tag']+'?phase_lookup='+str(time.time_ns())],check=False)
            assert absence.returncode and __import__('json').loads(absence.stdout)['status']=='404'
            assert time.time() < once['deadline_unix']
            release = api(repo+'/releases',value=dict(tag_name=once['tag'],target_commitish=commit,
                name=f"{outcome['method']} {outcome['task']} formal result",
                body='Actual formal assignment, including the complete preserved technical censor and audit evidence.',
                draft=False,prerelease=False))
            save(meta,enc(dict(id=release['id'],url=release['html_url'],commit=commit,tag=once['tag'])))
        proof = finish_parts(out,proof_path)
        assert proof['snapshot_sha256'] == outcome['snapshot_sha256']
        return proof
    finally:
        transport.api = base_api


if __name__=='__main__':
    print(enc(finish(Path(sys.argv[1]).absolute(),sys.argv[2])).decode())
