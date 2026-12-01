"""Plot actual PSF and PCBF tracks and clearances for the archived Dec 1 round."""

from hashlib import sha256
import json
from pathlib import Path
import sys

from matplotlib import pyplot as plt
import numpy as np

from experiments.manual_four_lane.record_block_reader import Reader


ROOT = Path(__file__).resolve().parents[2]
FORMAL = ROOT/'runs/manual_dec01_morning_approval_filters'
ASSIGNMENTS = [('PSF', 'common_03', '#235eac', '-'), ('PCBF', 'common_02', '#9c4a15', '--')]


def read(path):
    return json.loads(path.read_bytes())


def run(output):
    result = read(FORMAL/'CORRECTED_FORMAL_RESULT.json')
    fig, (track, clearance) = plt.subplots(2, 1, figsize=(8.2, 6.3), layout='constrained')
    goal = None
    for method, task_id, color, style in ASSIGNMENTS:
        root = FORMAL/'assignments'/method/task_id
        actual = root/'actual'
        saved = actual/'RESULT.json'
        assert sha256(saved.read_bytes()).hexdigest() == result['outcomes'][method]['result_sha256']
        row = read(saved)
        task = read(root/'PILOT_TASK.json')
        record = Reader(actual/'PHYSICAL_RECORDS.blocks', row['physical']['packed_physical'])
        state = record.arrays(np, full=True)
        trace = record.arrays(np, full=False)
        xy = state['qpos'][:, :2]
        assert np.allclose(xy[0], task['start_xy'], atol=1e-8, rtol=0)
        assert np.allclose(xy[-1], row['physical']['final_body'][:2], atol=1e-8, rtol=0)
        assert row['physical']['minimum_actual_clearance_m'] == trace['clearance'].min()
        tick = row['physical']['first_actor_detection']['native_tick']
        normal = result['outcomes'][method]['normal_applied_native']
        text = f'{method} {task_id}'
        track.plot(*xy.T, label=text, color=color, linewidth=2, linestyle=style, alpha=.83)
        track.scatter(*xy[tick], color=color, marker='o', s=23, zorder=3)
        track.scatter(*xy[-1], color=color, marker='x', s=38, zorder=3)
        clearance.plot(trace['time'], trace['clearance'], color=color, linewidth=1.3,
                       linestyle=style, alpha=.85)
        clearance.scatter(state['time'][tick], trace['clearance'][tick-1], s=24, color=color, zorder=3)
        clearance.axvline(state['time'][normal], color=color, linewidth=1.1, linestyle=':')
        if goal is None:
            goal = task['goal_xy']
        assert goal == task['goal_xy']
    track.scatter(*goal, marker='*', color='#1c2530', s=100, label='Goal', zorder=3)
    track.set(xlabel='World x (m)', ylabel='World y (m)', aspect='equal', title='Actual vehicle paths')
    track.legend(frameon=False, loc='upper right')
    clearance.axhline(.15, color='#6b7280', linestyle='--', linewidth=1.1, label='0.15 m gate')
    clearance.set(xlabel='Simulated time (s)', ylabel='Actual clearance (m)', title='Full recorded clearance')
    clearance.legend(frameon=False, loc='upper right')
    for axis in (track, clearance):
        axis.grid(color='#c8d0da', linewidth=.55, alpha=.6)
        axis.set_axisbelow(True)
        axis.spines[['right', 'top']].set_visible(False)
    fig.suptitle('December 1 · PSF and PCBF', fontsize=15, weight='bold')
    fig.supxlabel('Dots: first actor detection. Crosses: final stop. Dotted lines: error stop begins.', fontsize=9)
    fig.savefig(output, dpi=160, facecolor='white')
    plt.close(fig)


if __name__ == '__main__':
    run(Path(sys.argv[1]))
