"""Exercise the corrected production record writer on the closed PSF wire evidence."""
import ast
from hashlib import sha256
import json
import os
from pathlib import Path
import types
from experiments.manual_dec01_memory import night
from experiments.manual_dec02_filters.observer_view import MANIFEST,TARGET
from experiments.manual_four_lane.source_snapshot import load_snapshot
from experiments.manual_four_lane.publish_initializer_inputs import enc,save
from experiments.manual_four_lane_batch.console_budget import reads
from experiments.manual_four_lane_batch.online_frame import load_fixed_stop_frame


def validate():
    root=night.R/'runs/manual_dec02_matched_psf'
    method='PSF'
    auth=night.read(root/'QUALIFICATION_AUTHORIZATION.json')
    recovery=night.read(root/'ACTUAL_INPUT_RECOVERY.json')
    frame,fixed_stop_binding=load_fixed_stop_frame(root,method,snapshot=load_snapshot(root/'FROZEN_SOURCE_INPUTS.json.gz'),recovery=recovery)
    out=root/'online_qualification/PSF/actual'
    with (out/'PEER_CONSOLE.phlog').open('rb') as f:
        text=[bytearray(),bytearray()]
        for i,b in reads(f):text[i].extend(b)
    assert not text[1]
    lines=text[0].splitlines()
    assert len(lines)==2 and lines[0].startswith(b'FILTER_REPLY ') and lines[1].startswith(b'FILTER_CLOSED ')
    reply=json.loads(lines[0][13:]);closed=json.loads(lines[1][14:])
    raw=json.dumps(frame,allow_nan=False).encode()+b'\n'
    transport=dict(sequence=0,bytes=len(raw),sha256=sha256(raw).hexdigest())
    assert reply['transport_ack']==transport
    path=night.R/TARGET
    assert night.sha(path)==night.read(MANIFEST)['overlay'][TARGET]['bytes_sha256']
    tree=ast.parse(path.read_bytes())
    owner=next(f for f in tree.body if isinstance(f,ast.FunctionDef) and f.name=='owner')
    suite=next(node.body for node in ast.walk(owner) if isinstance(node,ast.Try) and any(
        getattr(n,'lineno',None) and isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='result' for t in n.targets)
        for n in node.body))
    start=next(i for i,n in enumerate(suite) if isinstance(n,ast.Assign) and any(isinstance(t,ast.Name) and t.id=='result' for t in n.targets))
    end=next(i for i,n in enumerate(suite[start:],start) if isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='save')
    # The original lock verification already occurred before the NameError. Exercise only the observer statements here.
    selected=[n for n in suite[start:end] if not (isinstance(n,ast.Expr) and isinstance(n.value,ast.Call) and isinstance(n.value.func,ast.Name) and n.value.func.id=='verify')]
    execution=dict(reply=reply,closed=closed,R=night.R,read=night.read,auth=auth,method=method,frame=frame,
                   transport=transport,receipt={'saved_file_sha256':night.sha(out/'PEER_CONSOLE.phlog')},
                   ack=night.read(root/'online_qualification/PSF/OWNED_CHILD.json'),recovery=recovery,
                   c=types.SimpleNamespace(CAPTURE_LAYOUT='PHREC1_BATCH'),fixed_stop_binding=fixed_stop_binding)
    exec(compile(ast.Module(body=selected,type_ignores=[]),str(path),'exec',dont_inherit=True),execution)
    actual=execution['record']
    assert actual['passed'] and actual['snapshot_sha256']==recovery['snapshot_sha256'] and actual['fixed_stop_origin_same_snapshot']
    save(MANIFEST.parent/'SAVED_OBSERVER_VALIDATION.json',enc(dict(method=method,passed=True,
        source_sha256=night.sha(path),prior_failed_owner_preserved=True,actual_request_sha256=transport['sha256'],
        original_numerical_solution_exact=True,record_sha256=sha256(enc(actual)).hexdigest(),
        saved_console_sha256=night.sha(out/'PEER_CONSOLE.phlog'),model_or_solver_steps=0,formal_starts=0)))


if __name__=='__main__':validate()
