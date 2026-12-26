"""Local paper bot. No account login or brokerage API."""
import argparse,csv,json,html,os,time,fcntl,subprocess,re,sys
from zoneinfo import ZoneInfo
from pathlib import Path
from engine import *
P=Path(__file__).resolve().parent
NY=ZoneInfo('America/New_York')
DATES=sessions()
def atomic(name,data):
    p=P/name;temp=p.with_suffix('.tmp')
    temp.write_text(data);os.replace(temp,p)
def write(name,obj):atomic(name,json.dumps(obj,indent=2,allow_nan=False))
def plan(cfg,source=P/"calendar.csv"):
    rows=[];seen=set()
    with open(source,encoding='utf-8-sig') as f:
        for r in csv.DictReader(f):
            if r['Status']!='Confirmed':continue
            t=r['Ticker'];a,first,b=window(r['Report'],r['Timing'],DATES)
            if not re.fullmatch('[A-Z][A-Z0-9.-]{0,9}',t) or not r['Sector'].strip():raise ValueError('Invalid issuer')
            if (t,r['Report']) in seen:raise ValueError('Duplicate report '+t)
            seen.add((t,r['Report']))
            prior=dt.date.fromisoformat(r['PriorReport']);asof=dt.date.fromisoformat(r['AsOf'])
            if not (prior<=asof<dt.date.fromisoformat(a)) or (dt.date.fromisoformat(a)-prior).days>160:raise ValueError('Stale or late input '+t)
            surprise=float(r['RevenueSurprisePct'])
            if not math.isfinite(surprise):raise ValueError('Invalid revenue surprise')
            score=cfg['scores'][bisect.bisect_right(cfg['cutoffs'],surprise)]
            rows.append(dict(ticker=t,sector=r['Sector'],entry=a,report=r['Report'],timing=r['Timing'],day1=first,exit=b,score=score,surprise=surprise))
    return sorted(rows,key=lambda x:(x['entry'],x['ticker']))
def latest(now):
    if now.date()>dt.date(2027,12,31):raise ValueError('NYSE calendar expired')
    return max(d for d in DATES if d<str(now.date()) or (d==str(now.date()) and now.hour>=18))
def quotes(t):
    # Public daily data only. The fixed host cannot be replaced using calendar fields.
    url='https://query1.finance.yahoo.com/v8/finance/chart/'+t+'?range=2y&interval=1d&events=splits'
    raw=subprocess.check_output(['curl','-q','-fsS','--max-time','30','--retry','1','-A','Mozilla/5.0',url])
    r=json.loads(raw)['chart']['result'][0]
    if r['meta']['symbol']!=t or r['meta']['currency']!=('CAD' if t=='CAD=X' else 'USD'):raise ValueError('Quote identity mismatch '+t+' '+str(r['meta']['symbol'])+' '+str(r['meta']['currency']))
    def day(s):return str(dt.datetime.fromtimestamp(s,dt.timezone.utc).date())
    q=r['indicators']['quote'][0]
    series={day(u):(a,b) for u,a,b in zip(r['timestamp'],q['open'],q['close']) if a and b}
    splits={day(z['date']):z['numerator']/z['denominator'] for z in r.get('events',{}).get('splits',{}).values()}
    return series,splits
def advance(state,rows,until,cfg,fetch=quotes):
    if cfg!=state['settings']:raise ValueError('Settings differ from the initialized portfolio')
    done=state['through']
    if [x for x in rows if x['entry']<=done]!=state['processed']:raise ValueError('Past signals changed. Restore previous calendar.')
    for t,h in state['positions'].items():
        if not any(x['ticker']==t and x['exit']==h['exit'] for x in rows):raise ValueError('Missing position schedule')
    dates=[d for d in DATES if done<d<=until]
    if not dates:return
    rng=random.Random(cfg['seed'])
    for x in state['processed']:rng.random()
    cache={}
    def quote(t):
        if t not in cache:cache[t]=fetch(t)
        return cache[t]
    for d in dates:
        sig=[x for x in rows if x['entry']==d];bars={}
        prior=DATES[DATES.index(d)-1]
        for t in sorted(set(state['positions'])|{x['ticker'] for x in sig}):
            data,splits=quote(t)
            if prior not in data or d not in data:raise ValueError('Missing prices for '+t+' on '+d)
            if d in splits and not float(splits[d]).is_integer():raise ValueError('Review non-integer corporate action '+t+' '+d)
            factor=math.prod(v for u,v in splits.items() if u>d)
            bars[t]=(data[prior][1]*factor,data[d][0]*factor,data[d][1]*factor,splits.get(d,1))
        rates=quote('CAD=X')[0]
        if d not in rates:raise ValueError('No USD/CAD observation for '+d)
        step(state,d,sig,bars,rates[d][1],rng)
        state['through']=d;state['processed'].extend(sig)
def render(s,rows):
    def fmt(v):return '—' if v is None else f'{v:,.4f}' if isinstance(v,float) else html.escape(str(v))
    def table(title,items,keys):
        return '<section><h2>'+title+'</h2>'+('<div><table><thead><tr>'+''.join('<th>'+k.replace('_',' ')+'</th>' for k in keys)+'</tr></thead><tbody>'+''.join('<tr>'+''.join('<td>'+fmt(r.get(k))+'</td>' for k in keys)+'</tr>' for r in items)+'</tbody></table></div>' if items else '<p>No records</p>')+'</section>'
    cfg=s['settings'];future=[x for x in rows if x['entry']>s['through']]
    equity=s['history'][-1]['cad'] if s['history'] else s['nav']*cfg['initial_fx']
    page=f"""<!doctype html><meta charset=utf-8><meta http-equiv="refresh" content="1800"><meta name=viewport content="width=device-width,initial-scale=1"><title>V6 / Paper ledger</title>
<style>body{{background:#eef2f0;color:#153841;max-width:1100px;margin:4% auto;padding:20px;font:16px/1.5 -apple-system,Arial,sans-serif}}section,header{{background:white;border-radius:15px;padding:21px;margin-bottom:16px}}header{{background:#103942;color:white}}small{{color:#98e2c7;font-size:13px;letter-spacing:2px}}h1{{margin:10px 0;font-size:39px}}h2{{font-size:18px;margin:0 0 10px}}table{{font-size:14px;text-align:left;border-collapse:collapse;width:100%;font-variant-numeric:tabular-nums}}td,th{{padding:11px 8px;white-space:nowrap;border-bottom:1px solid #e1e9e6}}th{{text-transform:uppercase;font-size:11px;color:#477064}}div{{overflow:auto}}p{{color:#466062}}</style>
<header><small>V6.0 &nbsp; / &nbsp; PAPER ONLY &nbsp; / &nbsp; NYSE</small><h1>C&#36;{equity:,.2f}</h1>Through {s['through']} · US&#36;{s['cash']:,.2f} available · {len(s['positions'])} of 20 slots occupied</header>
<p>Local simulation · Modeled IBKR Canada Tiered fees · No orders sent. Scores are historical excess returns in percentage points. Dates show the confirmed input list only.</p>"""
    page+=table('Upcoming signals',future,['ticker','entry','report','timing','day1','exit','score','sector'])
    page+=table('Open positions',s['positions'].values(),['ticker','shares','entry','exit','paid'])
    page+=table('Simulated fills · USD',s['fills'][::-1],['day','ticker','side','shares','price','fee','net_pct'])
    page+=table('Skipped signals',s['skips'][::-1],['day','ticker','reason'])
    page+='<p>Entry at the opening auction model, 10 sessions before the reaction. Exit at the close of reaction session 7. Review calendar changes before each run.</p>'
    atomic('dashboard.html',page)
def run(offline=False):
    with open(P/'.lock','a') as lock:
        fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        cfg=json.loads((P/'settings.json').read_text());rows=plan(cfg)
        file=P/'state.json'
        if file.exists():s=json.loads(file.read_text())
        else:
            s=portfolio(cfg['capital_cad'],cfg['initial_fx'])
            s.update(settings=cfg,through=DATES[0],processed=[])
        if not offline:advance(s,rows,latest(dt.datetime.now(NY)),cfg)
        render(s,rows);write('state.json',s)
        print('Paper only | through',s['through'],'| positions',len(s['positions']),'| simulated fills',len(s['fills']),'| future events',sum(r['entry']>s['through'] for r in rows),flush=True)
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--offline',action='store_true');p.add_argument('--watch',action='store_true')
    args=p.parse_args()
    while True:
        try:run(args.offline)
        except Exception as e:
            print('Update stopped. No portfolio changes committed.',e,file=sys.stderr)
            if not args.watch:raise
        if not args.watch:break
        time.sleep(1800)
