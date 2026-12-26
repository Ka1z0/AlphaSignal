"""Append verified future events only. Does not access the network."""
from bot import *
import io
def merge(path):
    with open(P/'.lock','a') as f:
        fcntl.flock(f,fcntl.LOCK_EX|fcntl.LOCK_NB)
        cfg=json.loads((P/'settings.json').read_text())
        with open(P/'calendar.csv') as source:
            reader=csv.DictReader(source);existing=list(reader);fields=reader.fieldnames
        with open(path,encoding='utf-8-sig') as source:
            reader=csv.DictReader(source);new=list(reader)
            if reader.fieldnames!=fields:raise ValueError('Use the supplied report template headers')
        if not new or any(r['Status']!='Confirmed' for r in new):raise ValueError('Expected confirmed events')
        today=str(dt.datetime.now(NY).date())
        for r in new:
            if r['AsOf']>today or window(r['Report'],r['Timing'],DATES)[0]<=today:
                raise ValueError('Only known, future-entry signals are allowed')
        buffer=io.StringIO()
        w=csv.DictWriter(buffer,fieldnames=fields);w.writeheader();w.writerows(existing+new)
        tmp=P/'calendar.pending'
        try:
            tmp.write_text(buffer.getvalue());plan(cfg,tmp)
            os.replace(tmp,P/'calendar.csv')
        finally:tmp.unlink(missing_ok=True)
if __name__=='__main__':
    merge(sys.argv[1]);run(True)
