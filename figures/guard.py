"""Reconstruct four trajectories, then plot the old and revised handover rule."""
from pathlib import Path
import json,sys,math,hashlib
import numpy as np
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib.font_manager import FontProperties
from matplotlib.lines import Line2D
from matplotlib.ticker import MultipleLocator
import zipfile
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
from simulate import read_case,replay
out=root/'output'/'guard'
out.mkdir(exist_ok=True,parents=True)
font=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
bold=FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Bold.ttc')
plt.rcParams.update({'axes.unicode_minus':False,'font.family':'DejaVu Sans','font.size':9,'pdf.fonttype':42})
def read(p):return json.loads(p.read_bytes())
def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
F=.24353421020226934
sources=[('N302_A_shooting','q3_transit_fresh','q3_n_whole_guard',8000),('F101_B_shooting','q3_review_shift','q3_nf_guard_sensitivity',4300)]
colors=['#A44727','#006D69'];dark='#17384A';line='#D6E1E5';mute='#456275'
fig,axs=plt.subplots(1,2,figsize=(7.28,3.25),dpi=200)
fig.subplots_adjust(left=.088,right=.978,bottom=.257,top=.795,wspace=.22)
info=[]
for idx,(case,old,new,t) in enumerate(sources):
    ax=axs[idx]
    ax.set_title(['(a)  N302_A    S10','(b)  F101_B    S05'][idx],loc='left',pad=9,color=dark,weight='bold',fontsize=10.4)
    ax.spines[['top','right']].set_visible(False)
    ax.spines[['bottom','left']].set_color('#92A8B0')
    ax.tick_params(axis='both',colors=mute,length=2.7,labelsize=8.6,pad=3)
    ax.grid(axis='y',color=line,lw=.65,zorder=0)
    ax.set_xlim(-1,65 if idx==0 else 99);ax.set_ylim(0,3.44 if idx==0 else 6.85)
    ax.set_xticks([0,10,20,30,40,50,60] if idx==0 else [0,20,40,60,80])
    ax.set_yticks([0,1,2,3] if idx==0 else [0,2,4,6])
    ax.set_xlabel('距改选决策的时间 / s',fontproperties=font,color=dark,fontsize=9.1,labelpad=3)
    if idx==0:ax.set_ylabel('距目标的距离 / m',fontproperties=font,color=dark,fontsize=9.1,labelpad=5)
    ax.axhline(.45,color='#8199A2',lw=.9,ls=(0,(2.4,2.4)),zorder=1)
    for j,folder in enumerate([old,new]):
        row,task=read_case(folder,case)
        r=row['records']['RESULT'];y=row['records']['CAUSAL_AUDIT']
        assert y['passed'] and row['records']['REPLAY']['passed']
        xy=replay(row,False)['qpos'][t-1:,:2]
        dd=np.linalg.norm(xy-np.asarray(task['goal_xy']),axis=1)
        assert abs(dd[-1]-y['terminal_distance_m'])<1e-10
        with zipfile.ZipFile(root/'decisions'/(folder+'.zip'))as z:
            raw=z.read(case+'.jsonl')
        ev=[json.loads(l)for l in raw.splitlines()]
        ti=t+(400 if j else 2100)
        action=next(e for e in ev if e.get('mode')=='candidate' and e['tick']==t)['result']
        assert len(action['commands'])==ti-t
        proof=next(e['proof'] for e in ev if e['kind']=='standalone' and e['tick']==ti)
        candidates=next((e['result']['certificates']for e in ev if e.get('mode')=='candidate' and e['tick']==ti),[])
        usable=sum(c['proof']['admitted'] and c['progress_m']>=.005 for c in candidates)
        ax.plot(np.arange(len(dd))*.01,dd,color=colors[j],lw=1.9,ls='-' if j else (0,(4,1.9)),zorder=3+j)
        ax.scatter([(ti-t)/100],[dd[ti-t]],s=25,marker='o',edgecolors=colors[j],facecolors='white',linewidths=1.2,zorder=6)
        ax.scatter([(len(dd)-1)*.01],[dd[-1]],s=15,marker='o',color=colors[j],zorder=6)
        xx=((len(dd)-1)*.01);yy=dd[-1]
        dx,dy,align={(0,0):(-3,19,'right'),(0,1):(5,-1,'left'),(1,0):(5,-1,'left'),(1,1):(-2,19,'right')}[idx,j]
        ax.annotate(f'{yy:.3f} m',(xx,yy),xytext=(dx,dy),textcoords='offset points',ha=align,va='center',fontsize=8.6,color=colors[j],
            bbox=dict(fc='white',ec='none',alpha=.85,boxstyle='round,pad=.06'))
        info.append(dict(case=case,source=folder,tick=t,first_followup=ti,initial_command=action['commands'][0],point_m=float(dd[ti-t]),gap_m=float(y['terminal_distance_m']),strict=r['classification']=='strict_arrival',standalone=proof['admitted'],static_mm=(proof['static_lower_m']-F)*1000,dynamic_mm=(proof['actor_lower_m']-F)*1000,
           checked=len(candidates),eligible=usable,trace_sha=row['trace_file_sha256'],log_sha=hashlib.sha256(raw).hexdigest()))
legend=[Line2D([],[],color=colors[0],lw=1.9,ls=(0,(4,1.9)),label='原规则'),Line2D([],[],color=colors[1],lw=1.9,label='保留整段否决'),Line2D([],[],color=dark,marker='o',ms=5,mfc='white',lw=0,label='下次复核'),Line2D([],[],color='#8199A2',ls=(0,(2.4,2.4)),lw=1,label='位置容差 0.45 m')]
fig.legend(handles=legend,ncol=4,loc='lower center',frameon=False,bbox_to_anchor=(.53,.004),labelcolor=dark,prop=font,handletextpad=.54,columnspacing=1.55,borderaxespad=.04)
fig.savefig(out/'Figure_G1.png',dpi=330,facecolor='white')
fig.savefig(out/'Figure_G1.pdf',facecolor='white')
fig.savefig(out/'Figure_G1_preview.png',dpi=145,facecolor='white')
(out/'case_data.json').write_text(json.dumps(info,ensure_ascii=False,indent=1)+'\n')
for z in info:print(z['case'],z['source'],z['static_mm'],z['dynamic_mm'],z['checked'],z['eligible'])

assert info==read(root/'data/case_data.json'), 'Case-level figure values changed'
