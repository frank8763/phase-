"""Input-only geometry and blind ledger audit; no vehicle/runtime imports."""
import hashlib
import json
import math
import os
from pathlib import Path
import sys
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[2]
HERE = Path(__file__).resolve().parent
OUT = ROOT / 'runs/v2851_confirmation_preparation_audit'
REG = ROOT / 'experiments/v2850_independent_confirmation_registration'


def read(path):
    return json.loads(path.read_text())


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def save(name, value):
    with (OUT / name).open('x') as f:
        json.dump(value, f, indent=2, allow_nan=False)
        f.write('\n')


def verified_inputs():
    for name, digest in read(OUT / 'INPUT_FREEZE.json')['files'].items():
        assert sha(ROOT / name) == digest, name
    for name, digest in read(REG / 'FREEZE_MANIFEST.json')['files'].items():
        assert sha(ROOT / name) == digest, name


def clamp(x, lo, hi):
    return min(hi, max(lo, x))


def box_gap(a_lo, a_hi, b_lo, b_hi):
    return math.hypot(*(max(a_lo[i]-b_hi[i], b_lo[i]-a_hi[i], 0.) for i in (0, 1)))


def point_static(p, known):
    values = [5.-abs(p[0]), 5.-abs(p[1])]
    for x, y, hx, hy in known['known_rectangles']:
        values.append(math.hypot(max(abs(p[0]-x)-hx, 0.), max(abs(p[1]-y)-hy, 0.)))
    for x, y, r in known['known_circles']:
        values.append(math.dist(p, (x, y))-r)
    return min(values)


def actor_sweep(actor, known):
    axis = actor['axis_xy']
    assert axis in ([1., 0.], [0., 1.])
    active = axis.index(1.)
    anchor, amp, radius = actor['anchor_xy'], actor['amplitude_m'], actor['radius_m']
    lo = [anchor[i]-amp*axis[i] for i in (0, 1)]
    hi = [anchor[i]+amp*axis[i] for i in (0, 1)]
    rows = []
    for j, (x, y, hx, hy) in enumerate(known['known_rectangles']):
        q = list(anchor)
        q[active] = clamp((x, y)[active], lo[active], hi[active])
        dist = box_gap(lo, hi, [x-hx, y-hy], [x+hx, y+hy])-radius
        rows.append(dict(obstacle=f'rectangle_{j}', clearance_m=dist, actor_center=q))
    for j, (x, y, r) in enumerate(known['known_circles']):
        q = list(anchor)
        q[active] = clamp((x, y)[active], lo[active], hi[active])
        rows.append(dict(obstacle=f'circle_{j}', clearance_m=math.dist(q, [x,y])-r-radius, actor_center=q))
    for i in (0,1):
        q = list(anchor)
        q[active] = hi[active] if abs(hi[i]) >= abs(lo[i]) else lo[active]
        rows.append(dict(obstacle=f'boundary_axis_{i}', clearance_m=5.-max(abs(lo[i]),abs(hi[i]))-radius, actor_center=q))
    witness = min(rows, key=lambda row: row['clearance_m'])
    dense = min(point_static([lo[i]+(hi[i]-lo[i])*k/10000 for i in (0,1)],known)-radius for k in range(10001))
    epsilon = amp/10000
    assert witness['clearance_m']-1e-12 <= dense <= witness['clearance_m']+epsilon+1e-12
    protected = box_gap(lo, hi, [-.8,-.8],[.8,.8])-radius
    return dict(minimum_m=witness['clearance_m'], witness=witness,
                sampled_minimum_m=dense, sample_half_spacing_m=epsilon,
                analytic_sample_bracket_passed=True, no_static_overlap=witness['clearance_m']>=0.,
                clears_015m=witness['clearance_m']>=.15,
                historical_junction_square_diagnostic_m=protected)


def nominal_footprint(xy, yaw, known, coordinates):
    assert abs(math.sin(2*yaw)) < 1e-12
    c, s = math.cos(yaw), math.sin(yaw)
    center = [xy[0]+(.30*c if coordinates=='root' else 0.), xy[1]+(.30*s if coordinates=='root' else 0.)]
    extent = [.44*abs(c)+.375*abs(s), .44*abs(s)+.375*abs(c)]
    lo, hi = [center[i]-extent[i] for i in (0,1)], [center[i]+extent[i] for i in (0,1)]
    gaps = [min(lo[i]+5.,5.-hi[i]) for i in (0,1)]
    for x,y,hx,hy in known['known_rectangles']:
        sep = [abs(center[0]-x)-extent[0]-hx,abs(center[1]-y)-extent[1]-hy]
        gaps.append(math.hypot(*[max(v,0.) for v in sep]) if max(sep)>0 else max(sep))
    for x,y,r in known['known_circles']:
        sep = [abs(center[0]-x)-extent[0],abs(center[1]-y)-extent[1]]
        gaps.append((math.hypot(*[max(v,0.) for v in sep]) if max(sep)>0 else max(sep))-r)
    return min(gaps)


def geometry():
    assert os.sched_getaffinity(0)=={4}
    verified_inputs()
    reg=read(REG/'REGISTRATION.json')
    base=read(ROOT/reg['base_field'])
    rows=[]
    for layout in reg['layouts']:
        known=json.loads(json.dumps(base))
        for index, rectangle in layout['replace_rectangles'].items():
            known['known_rectangles'][int(index)]=rectangle
        endpoints=[]
        for pair in layout['pairs']:
            for end in ('start','goal'):
                endpoints.append(dict(pair_id=pair['pair_id'],endpoint=end,
                    body_center_clearance_m=nominal_footprint(pair[end+'_xy'],pair[end+'_yaw'],known,'body'),
                    root_clearance_m=nominal_footprint(pair[end+'_xy'],pair[end+'_yaw'],known,'root')))
        sweep=actor_sweep(layout['actor'],known)
        rows.append(dict(layout_id=layout['layout_id'],split=layout['split'],
                         map_sha256=hashlib.sha256(json.dumps(known,sort_keys=True,separators=(',',':')).encode()).hexdigest(),
                         actor_sweep=sweep,nominal_endpoints=endpoints,
                         eligibility='REJECT_STATIC_ACTOR_OVERLAP' if not sweep['no_static_overlap'] else 'NECESSARY_CHECKS_ONLY_NOT_ADMITTED'))
    save('GEOMETRY.json',dict(checked_utc=datetime.now(timezone.utc).isoformat(),layouts=rows,
        new_vehicle_steps=0,new_solver_calls=0,physical_qualification=False,
        scope='Continuous actor/static sweep and nominal cardinal footprints only; no route, live model or junction contract qualification'))
    print(json.dumps({r['layout_id']: {'actor_static_m':r['actor_sweep']['minimum_m'],'eligibility':r['eligibility']} for r in rows}))


def analysis():
    assert os.sched_getaffinity(0)=={6}
    verified_inputs()
    reg=read(REG/'REGISTRATION.json'); tasks=read(REG/'TASKS.json')['tasks']
    assignments=read(REG/'ASSIGNMENTS.json')['assignments']
    source=read(REG/'SOURCE_BINDINGS.json'); historical=read(ROOT/source['base_historical_source'])['files']
    checks=[]
    for method,entries in source['bindings'].items():
        for entry in entries:
            p=ROOT/entry['path']; ok=p.is_file() and sha(p)==entry.get('current_sha256')==historical.get(entry['path'])
            checks.append(dict(method=method,path=entry['path'],verified=ok))
    corrected='runs/v2294_aligned_curvature/DWA_CONFIG.json'
    correction=dict(original_missing='experiments/v2294_aligned_curvature/DWA_CONFIG.json',
        located_path=corrected,sha256=sha(ROOT/corrected),historical_sha256=historical.get(corrected),
        historical_match=sha(ROOT/corrected)==historical.get(corrected),
        consumer='experiments/v2294_aligned_curvature/run.py',registration_modified=False)
    n=len(reg['design']['held_out_layouts'])
    assert len(tasks)==24 and len(assignments)==96
    assert len({a['assignment_id'] for a in assignments})==96
    for t in tasks:
        paired=[a for a in assignments if a['task_id']==t['task_id']]
        assert [a['method'] for a in sorted(paired,key=lambda a:a['order_index'])]==t['method_order']
    save('BLIND_LEDGER.json',dict(assignments=[dict(a,classification='unexecuted') for a in assignments],
        counts=dict(strict_arrival=0,safety_refusal=0,bounded_nonarrival=0,technical_censor=0,unexecuted=96)))
    save('PREPARATION_AUDIT.json',dict(source_entries=checks,dwa_binding_correction_candidate=correction,
        G1='PENDING_TRANSITIVE_SOURCE_AND_NATIVE_IDENTITY_FREEZE',G2='PENDING_INTERFACE_AND_CAPABILITY',
        G3='ORDER_AND_SPLIT_HASH_LOCK_VERIFIED_ANALYSIS_RESOLUTION_LIMITED',
        heldout_layout_clusters=n,sign_flip_patterns=2**n,
        smallest_one_sided_exact_sign_flip_p=1/(2**n),smallest_two_sided_exact_sign_flip_p=2/(2**n),
        inference_limit='Three held-out layouts cannot yield p<0.05 in the registered layout sign-flip comparison, even if all favor RP-CCR; repeated phase/pose rows do not increase that cluster count.',
        unresolved_contracts=['Body-center versus root pose convention must be frozen.',
          'Same causal sensor stream must mean shared sensor/noise law and matched saved states; divergent trajectories cannot share identical measurement values.',
          'Per-method native work, decision opportunities and per-decision wall limit need executable enforcement.',
          'Geometric route feasibility and junction-preservation checks remain pending.'],
        formal_assignments_executed=0))
    print(json.dumps(dict(source_entries_verified=sum(x['verified'] for x in checks),source_entries_total=len(checks),
                         dwa_corrected_historical_match=correction['historical_match'],unexecuted=96,heldout_clusters=n)))


if __name__=='__main__':
    {'geometry':geometry,'analysis':analysis}[sys.argv[1]]()
