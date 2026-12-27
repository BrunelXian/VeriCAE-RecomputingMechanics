"""Small exhaustive sweeps with tied breakpoints and unresolved crossings."""
from fractions import Fraction as Q
from itertools import product
import unittest
from src.latency import sweep,score,label_hits
from src.lag_transfer import choose


def data(numbers,width=Q(0)):
    out={}
    for j,x in enumerate(numbers,3):
        if x is None:
            continue
        row=dict(omega=(x-width,x+width),unchanged=False)
        before=out.get(j-1)
        row['delta']=None if not before else (abs(numbers[j-4]-x),)*2
        out[j]=row
    return out


class Stopping(unittest.TestCase):
    def test_brute_force_first_decision(self):
        for samples in ([1,3,4,3,2,2,2,2,2],[1,1,1,1,1],[2,3,None,3,4,4,4,4,4]):
            d=data(samples)
            for k in range(1,5):
                sweep_rows=list(sweep([{'data':d}],'omega',False,False,k))
                for eps in [0,Q(1,2),1,2,10]:
                    hit,=[r for a,b,r in sweep_rows if a<=eps and (b is None or eps<b)]
                    self.assertEqual(hit,[{choose(d,k,eps)}])

    def test_uncertain_steps_are_outer_not_point_estimates(self):
        centers=(4,5,7,8)
        half=Q(1,10)
        events=list(sweep([{'data':data(centers,half)}],'omega',False,False,1))
        for eps in (Q(4,5),1,Q(6,5),2):
            choices,=[c[0] for a,b,c in events if a<=eps and (b is None or eps<b)]
            for signs in product((-1,0,1),repeat=4):
                trial=data([v+j*half for v,j in zip(centers,signs)])
                self.assertIn(choose(trial,1,eps),choices)

    def test_reporting_index_and_group_label(self):
        cases=[dict(hits={5:True,6:False}) for _ in range(15)]
        actual=[{8,9} for _ in range(15)]
        best,marks=score(cases,actual,3,[5,5,5])
        self.assertEqual(best,(15,3))
        self.assertEqual(marks,[0,0,3,0])
        self.assertEqual(label_hits(actual,[7,7,8],0),1)
        self.assertEqual(label_hits(actual,[8,9,10],0),2)

    def test_no_guessed_borderline(self):
        samples=data((3,4,5,6))
        samples[5]['delta']=(Q(9,10),Q(11,10))
        with self.assertRaisesRegex(ValueError,'unresolved'):
            choose(samples,3,Q(1))
