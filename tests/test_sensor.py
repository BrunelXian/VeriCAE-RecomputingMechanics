from fractions import Fraction as Q
import unittest
from src.probe import polynomial,solve_one,measurements,experiments,rounded
from src.sensor import ALL,legendre,invert,green,transfer,field,state,row,coeff_bounds
from src.probecheck import values,decisions
from src.dispatch import read
from pathlib import Path

NOMINAL=read(Path(__file__).resolve().parents[1]/'inputs/B01.json')
CHANNELS=('w16','w0','t0','t4','t6','t2','t13','t14')


class Probes(unittest.TestCase):
    def test_independent_bases(self):
        for j in range(4,9):
            a=legendre(j)
            for d in range(j):
                self.assertEqual(sum(x/(1+i+d) for i,x in enumerate(a)),0)
            p=list(map(Q,polynomial({str(j):'1/3'})))
            p[0]-=1
            self.assertEqual(p[:j+1],[x/3 for x in a])
            for slope in (False,True):
                self.assertEqual(green(Q(1),j,slope),0)
        with self.assertRaises(ValueError):
            polynomial({4:'1/2',5:'-1/2'})

    def test_odd_mode_is_invisible_at_midpoint(self):
        self.assertEqual(row('w8')[4],0)
        self.assertNotEqual(row('w8')[3],0)
        self.assertNotEqual(row('t8')[4],0)

    def test_design_with_two_interior_points_has_a_null_direction(self):
        total=Q(1815,2017)
        self.assertLess(total,Q(9,10))
        d=[Q(0)]*3+[Q(i,2017) for i in [199,528,1088,0,0]]
        fp=field(d,1000)
        for key in CHANNELS[:5]:
            self.assertEqual(fp[key],0)
        for key in CHANNELS[5:]:
            self.assertNotEqual(fp[key],0)

    def test_duplicate_and_missing_channels(self):
        with self.assertRaises(ValueError):
            invert([row(v) for v in CHANNELS[:-1]]+[row('t13')])
        with self.assertRaises(ValueError):
            transfer(dict.fromkeys(CHANNELS[:-1],'1'),1000)
        with self.assertRaises(ValueError):
            row('w17')

    def test_signed_half_even(self):
        self.assertEqual(rounded('0.00000005',7),'0.0000000')
        self.assertEqual(rounded('-0.00000015',7),'-0.0000002')
        self.assertEqual(rounded('1/3',10),'0.3333333333')

    def test_blind_holdout_encloses_independent_mixed_inputs(self):
        models=experiments(NOMINAL['params'],253)
        c=next(m for m in models.values() if m['truth']=='mixed')
        c.update(weights={'4':'-1/23','7':'11/21','8':'1/15'},translation='791/3',rotation='876233540')
        c['factors']=polynomial(c['weights'])
        raw=solve_one(c)['exact']
        z=state(c['params'],c['translation'],c['rotation'],c['weights'])
        found=values(raw)
        self.assertEqual(found,field(z,1000))
        fit,forecast=transfer(measurements(raw,CHANNELS),1000)
        self.assertEqual(len(forecast),26)
        for k,(a,b) in forecast.items():
            self.assertLessEqual(a,found[k])
            self.assertLessEqual(found[k],b)
        for k,(a,b) in coeff_bounds(fit).items():
            self.assertLessEqual(a,Q(c['weights'].get(k,'0')))
            self.assertLessEqual(Q(c['weights'].get(k,'0')),b)

    def test_field_failure_cannot_be_hidden_by_exact_end_match(self):
        models=experiments(NOMINAL['params'],68)
        for m in models.values():
            if m['truth'] in ('P5','balance','nominal'):
                raw=solve_one(m)['exact']
                self.assertEqual(decisions(NOMINAL,raw,False)['status'],'done')
                self.assertEqual(decisions(NOMINAL,raw,True)['status'],'done' if m['truth']=='nominal' else 'failed')
