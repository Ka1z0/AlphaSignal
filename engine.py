"""Shared paper execution engine. No broker client or trade endpoints."""
import datetime as dt, bisect, math, random
from collections import Counter

def fee(q,value,sale=False):
    commission=min(value*.01,max(.35,q*.0035))
    return round(commission+q*.000003+(.0000206*value+min(9.79,q*.000195) if sale else 0)+(.0022*q+.000735*commission),2)

def fxfee(usd):
    return max(2,.00002*usd)

def sessions():
    holidays=set("""2026-12-25 2027-01-01 2027-01-18 2027-02-15 2027-03-26 2027-05-31 2027-06-18 2027-07-05 2027-09-06 2027-11-25 2027-12-24""".split())
    d=dt.date(2026,12,24); dates=[]
    while d.year<=2027:
        if d.weekday()<5 and str(d) not in holidays: dates.append(str(d))
        d+=dt.timedelta(days=1)
    return dates

def window(report,timing,dates):
    dt.date.fromisoformat(report)
    if timing not in ('BMO','AMC'):raise ValueError('Timing must be BMO or AMC')
    j=(bisect.bisect_left if timing=='BMO' else bisect.bisect_right)(dates,report)
    if j<11 or j+6>=len(dates):raise ValueError('Window outside installed calendar: '+report)
    return dates[j-10],dates[j],dates[j+6]

def portfolio(cap,fx):
    if not (0<cap<1e10 and 0<fx<100):raise ValueError('Invalid capital or FX')
    cash=cap/fx-fxfee(cap/fx)
    if cash<=0:raise ValueError('Capital too small')
    return dict(cash=cash,nav=cash,positions={},fills=[],skips=[],history=[])

def step(state,day,signals,bars,fx,rng):
    """One completed session. bars[t] = prior close, open, close, split multiplier."""
    held=state['positions'];cash=state['cash'];nav=state['nav']
    if state['history'] and state['history'][-1]['day']>=day:raise ValueError('Session already processed')
    if not (0<fx<100):raise ValueError('Invalid FX')
    for t in set(held)|{x['ticker'] for x in signals}:
        if t not in bars or not all(math.isfinite(v) and v>0 for v in bars[t]):raise ValueError('Missing or invalid bar '+t+' '+day)
    for t,h in held.items():
        if h['exit']<day:raise ValueError('Missed exit')
        h['shares']*=bars[t][3]
    sectors=Counter(h['sector'] for h in held.values())
    ranked=sorted([(-x['score'],rng.random(),x) for x in signals])
    for neg,_,x in ranked:
        t=x['ticker'];s=x['sector'];prev,op,cl,split=bars[t]
        limit=math.floor(prev*102)/100
        if limit<=0:raise ValueError('Invalid price limit')
        q=int(min(nav*.05,cash)/limit)
        while q and q*limit+fee(q,q*limit)>cash:q-=1
        fill=op*1.0002
        reason=next((why for cond,why in [
            (not math.isfinite(neg) or neg>=-.10,'Score'),(t in held,'Duplicate'),
            (len(held)>=20,'Position cap'),(sectors[s]>=4,'Sector cap'),
            (cash<nav*.005 or q<1,'Insufficient allocation'),(fill>limit,'Above limit')] if cond),None)
        if reason:
            state['skips'].append(dict(day=day,ticker=t,reason=reason));continue
        cost=fill*q;charge=fee(q,cost)
        cash-=cost+charge;sectors[s]+=1
        held[t]=dict(x,shares=q,entry=day,paid=cost+charge)
        state['fills'].append(dict(day=day,ticker=t,side='BUY',shares=q,price=fill,fee=charge,net_pct=None))
    if len(held)>20 or max(sectors.values(),default=0)>4 or cash<-.000001:raise ValueError('Portfolio limits breached')
    for t,h in list(held.items()):
        if day==h['exit']:
            fill=bars[t][2]*.9998;qty=h['shares'];value=fill*qty;charge=fee(qty,value,True)
            cash+=value-charge
            state['fills'].append(dict(day=day,ticker=t,side='SELL',shares=qty,price=fill,fee=charge,net_pct=100*((value-charge)/h['paid']-1)))
            del held[t]
    state['cash']=cash;state['nav']=cash+sum(h['shares']*bars[t][2] for t,h in held.items())
    state['history'].append(dict(day=day,usd=state['nav'],cad=state['nav']*fx,cash=cash,count=len(held)))
