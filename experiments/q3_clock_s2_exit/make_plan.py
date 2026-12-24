from itertools import permutations
from random import Random
from pathlib import Path
import json
arms=('live_full','live_shooting','live_ablated')
def plan():
 rng=Random(2026122403); rows=[]
 for f in range(4):
  orders=[]
  for _ in range(2): orders.append(list(rng.choice(list(permutations(arms)))))
  for i in range(2):
   name=f'S{f+1}{i+1:02d}'; order=orders[i]
   rows += [dict(case=name+'_A',layout=name,phase='A',family_index=f,draw=9020+i,omega=.065,order=order),dict(case=name+'_B',layout=name,phase='B',family_index=f,draw=9020+i,omega=.065,order=list(reversed(order)))]
 rng.shuffle(rows);assert len(rows)==16 and len({x['layout'] for x in rows})==8
 return rows
if __name__=='__main__': Path('cases.json').write_text(json.dumps(plan(),indent=1))
