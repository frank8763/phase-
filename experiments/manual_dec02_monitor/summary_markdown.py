"""Render the current matched-cohort count and evidence table from owned artifacts."""
from collections import Counter

from experiments.manual_dec01_memory import night
from experiments.manual_dec02_monitor.checkpoint import collect, replace

ROOT=night.REGISTRY.parent
STATES={'whole':'到达', 'valid_refusal':'有效拒绝', 'technical':'技术删失',
        'closed_local':'本地结束待归档', 'running':'运行中'}


def render(snapshot=None):
    data=collect() if snapshot is None else snapshot
    counts=data['counts']
    closed=sum(counts[key] for key in ('whole','valid_refusal','technical'))
    lines=['# Phase 四算法共同任务',
           '',f"核对时间：{data['checked']}",
           '',f"正式任务共 48 项，{closed} 项已核验归档，{counts['closed_local']} 项本地结束待归档，"
              f"{counts['running']} 项运行中，{data['unexecuted']} 项未执行。",
           '', '| 算法 | 到达 | 有效拒绝 | 技术删失 | 本地结束待归档 | 运行中 | 未执行 |',
           '|---|---:|---:|---:|---:|---:|---:|']
    for method, slots in data['per_method'].items():
        tally=Counter(slots.values())
        lines.append('| '+method+' | '+' | '.join(str(tally[name]) for name in STATES)
                     +f" | {12-len(slots)} |")
    lines+=['','## 正式任务证据','',
            '| 算法 | 任务 | 结果 | 完整记录步数 | 重放步数 | 重放最大误差 | 独审 | 远端归档 |',
            '|---|---|---|---:|---:|---:|---|---|']
    for method, slots in data['per_method'].items():
        name=night.ROOTS[method]
        if method in ('PSF','PCBF') and not name.endswith('_observer'):
            name+='_observer'
        for task,state in slots.items():
            owner=night.R/'runs'/name/'assignments'/method/task
            result=owner/'actual/RESULT.json'
            proof=owner/'AFTERNOON_FORMAL_REMOTE_CLOSURE.json'
            r=night.read(result) if result.is_file() else {}
            raw=night.read(proof) if proof.is_file() else {}
            if r and (owner/'COMPLETION.json').is_file():
                assert night.read(owner/'COMPLETION.json')['result_sha256']==night.sha(result)
            replay=r.get('replay') or {}
            audit=(r.get('independent_audit') or {}).get('passed')
            audit_text='通过' if audit is True else '未通过' if audit is False else '待核'
            release=(f"[Release {raw['release_id']}]({raw['release_url']})"
                     if raw.get('all_actual_Git_block_member_whole_index_SHA') else '待核')
            fields=(method,task,STATES[state],r.get('fully_recorded_native'),r.get('own_replay_native'),
                    replay.get('maximum_qpos_qvel_ctrl_mocap_error'),audit_text,release)
            lines.append('| '+' | '.join('—' if value is None else str(value) for value in fields)+' |')
    lines+=['','## 同源资格','',
             '| 算法 | 冻结源远端核验 | 固定停车记录、重放与独审 | 在线 | 容量 | 全套准入远端核验 |',
             '|---|---|---|---|---|---|']
    for method,stages in data['stages'].items():
        name=night.ROOTS[method]
        if method in ('PSF','PCBF') and not name.endswith('_observer'):
            name+='_observer'
        source=night.R/'runs'/name
        def pass_status(value):
            if value.get('passed') is True:
                return '通过'
            if value.get('passed') is False:
                return '未通过'
            return '进行中' if value.get('owner',{}).get('live') else '待核'
        online=source/'online_qualification'/method/'COMPLETION.json'
        online_read=night.read(online) if online.is_file() else {}
        fixed=stages.get('qualification/'+method,{})
        full=stages.get('READY_REMOTE_CLOSURE.json') or {}
        values=(method, str((stages.get('ACTUAL_INPUT_RECOVERY.json') or {}).get('release_id','待核')),
            pass_status(fixed),pass_status(online_read),pass_status(stages.get('capacity_qualification/'+method,{})),
            str(full.get('release_id','待核')))
        lines.append('| '+' | '.join(values)+' |')
    failure=ROOT/'PSF_OBSERVER_CAPACITY_FAILURE.json'
    if failure.is_file():
        diag=night.read(failure)
        lines+=['',f"PSF 修复版停车资格已回读核验 Release {diag['fixed_archive_release']}。"
                   '容量验证在首个预测样本比对时因目录绑定走错分支而失败，该次资格已消耗。']
    replace(ROOT/'OVERNIGHT_SUMMARY.md',('\n'.join(lines)+'\n').encode())


if __name__=='__main__':
    render()
