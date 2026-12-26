"""Audit the paper engine against saved V6 trades without touching forward state."""
from engine import *
import csv,json
from pathlib import Path
from collections import defaultdict
P=Path(__file__).resolve().parent
def read(n):
    with open(P.parent/'outputs/exit-study'/(n+'.csv')) as f:return list(csv.DictReader(f))
m=read('market');dates=[r['Date'] for r in m];ix={d:i for i,d in enumerate(dates)}
state=portfolio(25000,float(m[1]['Fx']));rng=random.Random(127)
book=defaultdict(list);bars=defaultdict(dict)
for x in read('windows'):
    a=x['A'];i=ix[a];t=x['T']
    book[a].append(dict(ticker=t,sector=x['S'],score=float(x['RevenueScore'] or -999),exit=dates[i+16]))
    for j in range(17):
        mult=lambda k:float(x['Delivery'] if k<10 else x['Q'+str(k-9)])
        # All stored marks are in entry-share equivalents. Apply the full quantity change on exit.
        c=float(x['P'+str(j)])
        bars[dates[i+j]][t]=(float(x['Prev']),float(x['Open']),c if j<16 else c/mult(16),1 if j<16 else mult(16))
for r in m[2:]:
    d=r['Date'];step(state,d,book[d],bars[d],float(r['Fx']),rng)
expected={(r['Ticker'],r['Entry']):r for r in read('day7-trades')}
active={}
for r in state['fills']:
    t=r['ticker']
    if r['side']=='BUY':
        ref=expected.pop((t,r['day']));assert int(ref['Shares'])==r['shares'];active[t]=ref
    else:
        ref=active.pop(t);assert r['day']==ref['Exit'] and abs(float(ref['NetUSDpct'])-r['net_pct'])<1e-7
assert not active and not expected
end=(state['nav']-fxfee(state['nav']))*float(m[-1]['Fx'])
assert abs(end-197499.7342)<.01
print('Matched',len(state['fills'])//2,'round trips. Ending CAD',round(end,2))
