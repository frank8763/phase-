"""Plot existing paired composite endpoints and branch evidence, not new science."""
import datetime
import hashlib
import io
import json
import os
import sys
import time
from pathlib import Path

R = Path(__file__).resolve().parents[2]
P = R / 'runs/v2152_weekend_research_program'
os.environ['MPLCONFIGDIR'] = str(P / 'V2197_MPL_CONFIG')
os.environ['MPLBACKEND'] = 'Agg'

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def used():
    return sum(d.stat().st_blocks * 512 + sum(q.lstat().st_blocks * 512 for q in d.rglob('*'))
               for d in [P, R / 'runs/v2181_combined_close_reservation'])

def main():
    assert os.sched_getaffinity(0) == {0}
    begin = time.monotonic()
    pre = json.loads((P / 'MECHANISM_FIGURE_PRECHARGE.json').read_text())
    a = R / 'runs/v2182_fairness_mechanism_diagnosis/RESULT.json'
    b = P / 'PAPER_MECHANISM_ENDPOINT_RECONCILIATION.json'
    assert sha(a) == '9dd8a1936c5ca1d7692503eb3f2fd8a5d7deb3e2ec06ac9ee13995ff92183768'
    result = json.loads(a.read_text()); endpoint = json.loads(b.read_text())
    assert endpoint['source_sha256'] == sha(a)
    pairs = result['mechanism_pairs']; rows = endpoint['paired_tasks']
    assert [v['task_id'] for v in pairs] == [v['task_id'] for v in rows]
    assert len(pairs) == 8 and len(result['mechanism_assignments']) == 20
    assert sum(v['whole_passed'] for v in result['mechanism_assignments']) == 8
    assert sum(v['full_qualified_whole'] for v in rows) == sum(v['ablated_qualified_whole'] for v in rows) == 2
    entered = [v['full_branch_entered'] for v in pairs]
    assert entered.count(True) == 3 and entered.count(False) == 2 and entered.count(None) == 3
    assert pairs[0]['selection_acceptance_divergence'] and pairs[0]['choice_divergence_observed'] is None
    assert pairs[3]['choice_divergence_observed'] is False and pairs[7]['full_branch_entered'] is False
    assert all(v['clean_causal_whole_benefit_established'] is False for v in pairs)
    notes = [
        'Admission differs; choice / gain unresolved',
        'Same refuge; both noncomplete',
        'Evidence incomplete',
        'Same refuge; both complete',
        'Evidence incomplete',
        'Temporal selection bypassed; noncomplete',
        'Evidence incomplete',
        'Temporal selection bypassed; both complete',
    ]
    data = [dict(endpoint_row=row, full_branch_entered=pair['full_branch_entered'],
                 choice_divergence_observed=pair['choice_divergence_observed'],
                 selection_acceptance_divergence=pair.get('selection_acceptance_divergence'),
                 display_note=note) for row, pair, note in zip(rows, pairs, notes)]
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.patches import Rectangle
    plt.rcParams.update({'font.family': 'DejaVu Sans', 'font.size': 11,
                         'svg.hashsalt': 'phase-v2197-mechanism-evidence', 'pdf.fonttype': 42})
    fig = plt.figure(figsize=(12.8, 6.1), facecolor='white')
    ax = fig.add_axes([.16, .23, .31, .57])
    ax.set_xlim(0, 3); ax.set_ylim(8, 0)
    ax.set_xticks([.5, 1.5, 2.5], ['Full\nwhole', 'Ablated\nwhole', 'Full branch\nentered'])
    ax.xaxis.tick_top(); ax.tick_params(axis='both', length=0, pad=11)
    ax.set_yticks([i + .5 for i in range(8)], [f"{row['task_id'][6:]}  {row['ablation']}" for row in rows])
    for spine in ax.spines.values(): spine.set_visible(False)
    green, grey, blue, yellow = '#147d64', '#edf0f3', '#2866a4', '#f8d886'
    for i, (row, branch) in enumerate(zip(rows, entered)):
        for j, value in enumerate([row['full_qualified_whole'], row['ablated_qualified_whole']]):
            ax.add_patch(Rectangle((j, i), 1, 1, facecolor=green if value else grey, edgecolor='white', linewidth=3))
            ax.text(j + .5, i + .5, str(value), ha='center', va='center', color='white' if value else '#48515b', fontsize=14, weight='bold')
        ax.add_patch(Rectangle((2, i), 1, 1, facecolor=yellow if branch is None else blue if branch else grey, edgecolor='white', linewidth=3))
        ax.text(2.5, i + .5, '?' if branch is None else 'yes' if branch else 'no', ha='center', va='center', color='white' if branch else '#303840', fontsize=12, weight='bold')
    ax.axhline(4, color='#7c8792', linewidth=.8)
    right = fig.add_axes([.49, .23, .49, .57], sharey=ax)
    right.set_xlim(0, 1); right.set_ylim(8, 0); right.axis('off')
    for i, note in enumerate(notes):
        right.text(0, i + .5, note, va='center', color='#37424c', fontsize=11)
    right.text(0, -.24, 'Saved selection evidence', weight='bold', color='#37424c')
    fig.text(.035, .945, 'Mechanism evidence across eight locked pairs', fontsize=18, weight='bold', color='#142630')
    fig.text(.035, .893, 'Qualified whole: full 2/8, ablated 2/8. Descriptive difference 0/8; no identified mechanism benefit.', fontsize=11, color='#37424c')
    fig.text(.035, .155, 'Whole: 1 = complete audited outcome; 0 = not established, including functional and technical/evidence noncompletion.', fontsize=10, color='#48515b')
    fig.text(.035, .112, 'Branch entry: 3 yes / 2 no / 3 unknown. Entry is not a changed choice or a causal arrival benefit.', fontsize=10, color='#48515b')
    fig.text(.035, .069, 'Twenty-assignment total: 8 whole = 4 unpaired NS controls + 4 assignments in two jointly successful pairs.', fontsize=10, color='#48515b')
    fig.text(.035, .027, 'Saved-record visualization only. Four new development phases / eight assignments remain unexecuted.', fontsize=9, color='#66717c')
    buffers = {}
    for extension in ['png', 'svg', 'pdf']:
        output = io.BytesIO()
        metadata = {'Date': None} if extension == 'svg' else {'CreationDate': None, 'ModDate': None} if extension == 'pdf' else {}
        fig.savefig(output, format=extension, dpi=130, metadata=metadata)
        buffers['mechanism_evidence_v2197.' + extension] = output.getvalue()
    plt.close(fig)
    buffers['MECHANISM_FIGURE_ROWS.json'] = json.dumps(dict(rows=data, endpoint_definition=endpoint['endpoint_definition'],
        causal_effect_or_equivalence_established=False, all20_preserved=True, paired_panel_excludes_four_unpaired_NS_controls=True),
        sort_keys=True, separators=(',', ':')).encode() + b'\n'
    # Check the whole output and cached-font allocation before writing any figure.
    forecast = used() + sum(((len(v) + 4095) // 4096) * 4096 for v in buffers.values()) + 16384
    assert forecast <= pre['joint_before'] + pre['new_metadata_figures_fontcache_allocated_upper'] < 2097152, ('ALLOCATED_CAP', forecast)
    assert sum(map(len, buffers.values())) <= 260 * 1024
    for name, raw in buffers.items():
        with (P / name).open('xb') as f: f.write(raw)
    assert time.monotonic() - begin < 120
    proof = dict(created_at=datetime.datetime.now(datetime.timezone(datetime.timedelta(hours=8))).isoformat(),
                 scope='SAVED_METADATA_FIGURE_NOT_NEW_CAUSAL_AUDIT_OR_EXPERIMENT',
                 inputs={str(a.relative_to(R)): sha(a), str(b.relative_to(R)): sha(b)},
                 renderer_source_sha256=sha(Path(__file__)), protocol_sha256=sha(Path(__file__).with_name('PROTOCOL.md')),
                 python_executable=sys.executable, python_version=sys.version, matplotlib_version=matplotlib.__version__,
                 outputs={name: dict(bytes=len(raw), sha256=hashlib.sha256(raw).hexdigest()) for name, raw in buffers.items()},
                 paired_tasks=8, full_qualified_whole=2, ablated_qualified_whole=2,
                 full_branch_entered=3, full_branch_not_entered=2, full_branch_unknown=3,
                 original120_mechanism20_new8_unchanged=True, all_new_model_Source_physics_replay_audit=0,
                 visual_inspection_pending=True, late_LOCAL_after_d6dae_sealed_V2185=True, wall_s=time.monotonic() - begin)
    raw = json.dumps(proof, sort_keys=True, separators=(',', ':')).encode() + b'\n'; assert len(raw) <= 8192
    with (P / 'MECHANISM_FIGURE_MANIFEST.json').open('xb') as f: f.write(raw)
    assert used() <= pre['joint_before'] + pre['new_metadata_figures_fontcache_allocated_upper']
    print(json.dumps(dict(paired=8, output_bytes=sum(map(len, buffers.values())), allocated=used(), new_experiments=0)))

if __name__ == '__main__':
    main()
