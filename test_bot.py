import unittest,copy
from bot import *
class TestPaper(unittest.TestCase):
    def setUp(self):
        self.cfg=json.loads((P/'settings.json').read_text())
        self.rows=plan(self.cfg)
        self.s=portfolio(25000,self.cfg['initial_fx'])
        self.s.update(settings=self.cfg,through=DATES[0],processed=[])
    def fake(self,t):
        v=1.43 if t=='CAD=X' else 100
        return {d:(v,v) for d in DATES},{}
    def test_holidays(self):
        self.assertEqual(window('2027-01-12','BMO',DATES),('2026-12-28','2027-01-12','2027-01-21'))
        self.assertEqual(window('2027-01-13','AMC',DATES),('2026-12-30','2027-01-14','2027-01-25'))
    def test_roundtrip(self):
        advance(self.s,self.rows,'2027-01-25',self.cfg,self.fake)
        self.assertEqual(len(self.s['fills']),10);self.assertFalse(self.s['positions'])
        self.assertLess(self.s['cash'],17399.35)
        old=copy.deepcopy(self.s);advance(self.s,self.rows,'2027-01-25',self.cfg,self.fake)
        self.assertEqual(old,self.s)
    def test_resume(self):
        other=copy.deepcopy(self.s)
        advance(self.s,self.rows,'2027-01-25',self.cfg,self.fake)
        for d in DATES[1:20]:advance(other,self.rows,d,self.cfg,self.fake)
        self.assertEqual(other,self.s)
        with self.assertRaises(ValueError):advance(other,[],'2027-01-26',self.cfg,self.fake)
    def test_missing(self):
        with self.assertRaises(ValueError):advance(self.s,self.rows,'2026-12-28',self.cfg,lambda t:({},{}))
    def test_limits(self):
        rows=[dict(self.rows[0],ticker=str(i),sector=str(i//8)) for i in range(60)]
        advance(self.s,rows,'2026-12-28',self.cfg,self.fake)
        self.assertEqual(len(self.s['positions']),20)
        self.assertLessEqual(max(Counter(x['sector'] for x in self.s['positions'].values()).values()),4)
        self.assertGreaterEqual(self.s['cash'],0)
    def test_expensive_gap(self):
        step(self.s,'2026-12-28',self.rows[:1],{'DAL':(100,103,100,1)},1.43,random.Random(1))
        self.assertEqual(self.s['skips'][0]['reason'],'Above limit')
    def test_split(self):
        step(self.s,'2026-12-28',self.rows[:1],{'DAL':(100,100,100,1)},1.43,random.Random(1))
        nav=self.s['nav']
        step(self.s,'2026-12-29',[],{'DAL':(50,50,50,2)},1.43,random.Random(1))
        self.assertEqual(nav,self.s['nav'])
if __name__=='__main__':unittest.main()
