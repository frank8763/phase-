"""From the audited S3/S4 records. No fitted/extrapolated values."""
import matplotlib as mpl
mpl.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
import json,os
from pathlib import Path
d=Path(__file__).resolve().parent
src=d.parent/'report/S3';post=d.parent/'report/S4'
out=d.parent/'output'
out.mkdir(exist_ok=True)
def get(dr,key):return json.loads((dr/(key+'.json')).read_bytes())['rows'][0]
font=fm.FontProperties(fname='/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc')
mpl.rcParams.update({'font.family':'DejaVu Sans','font.size':8.8,'axes.linewidth':.55,'axes.spines.top':False,'axes.spines.right':False,'axes.edgecolor':'#9eb0b5','axes.labelcolor':'#263f47','xtick.color':'#24404d','ytick.color':'#24404d'})
fig,axs=plt.subplots(1,2,figsize=(7.1,2.12),sharey=True)
fig.subplots_adjust(left=.09,right=.975,top=.835,bottom=.246,wspace=.15)
navy='#162f42';teal='#007a72';rust='#b54821'
for i,(a,k,desc) in enumerate(zip(axs,['S__S301_A_live_full','S2__S102_B_live_full'],['(a)  S · S301_A      实际等待少 0.35 s','(b)  S2 · S102_B      等待时间与预计一致'])):
 z=get(src,k);q=get(post,k);ts=[-100,-50,0,50,100];x=[j/100 for j in ts];y=[z['trials'][str(j)]['action']*1000 for j in ts]
 actual=(z['actual']-z['lead'])/100
 before=q['cells']['old']['action']*1e3;after=q['cells']['both']['action']*1e3
 a.set_title(desc,loc='left',fontproperties=font,fontsize=9.6,color=navy,pad=5)
 a.set_axisbelow(True);a.set_ylim(-31,51);a.set_xlim(-1.08,1.08);a.set_xticks(x,labels=['−1','−0.5','0','0.5','1']);a.set_yticks([-20,0,20,40])
 a.grid(axis='y',color='#dbe3e5',lw=.55)
 a.axhline(0,color='#667c86',ls='--',lw=.85)
 a.plot(x,y,'o-',ms=3.8,lw=1.55,color=teal,zorder=4)
 a.plot([actual,actual],[before,after],lw=1.1,ls=':',color=navy,zorder=5)
 a.scatter([actual],[before],marker='o',facecolor='white',edgecolor=navy,s=24,zorder=6)
 a.scatter([actual],[after],marker='D',facecolor=rust,edgecolor='white',lw=.55,s=24,zorder=7)
 a.tick_params(axis='both',length=2.5,pad=2,labelsize=8.5)
 if i==0:
  a.set_ylabel('运动动态余量 / mm',fontproperties=font,fontsize=9)
  for val,dx,dy,col in [(before,-.39,17,navy),(after,.29,-17,rust)]:
   a.annotate(f'{val:+.2f}'.replace('-','−'),(actual,val),xytext=(actual+dx,val+dy),textcoords='data',ha='center',va='center',color=col,fontsize=8.5,arrowprops={'arrowstyle':'-','lw':.6,'color':col,'shrinkB':4})
 else:
  for val,dy,col in [(before,7,navy),(after,1,rust)]:
   a.text(.1,val+dy,f'{val:+.2f}'.replace('-','−'),color=col,va='center',fontsize=8.6)
fig.text(.54,.026,'相对预计放行时刻的偏移 / s',fontproperties=font,fontsize=9,ha='center',color=navy)
fig.savefig(out/'timing.png',dpi=360,facecolor='white')
fig.savefig(out/'timing_preview.png',dpi=145,facecolor='white')
