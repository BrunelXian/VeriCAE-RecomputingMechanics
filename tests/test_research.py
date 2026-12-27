import copy
import json
import math
import unittest
from decimal import Decimal as D
from pathlib import Path

from src import modal,series,ritz,regression
from src.cases import model,cases
from src.dispatch import read
from src.host import validate_delivery

ROOT=Path(__file__).resolve().parents[1]


def recompute(name):
    case=read(ROOT/'inputs'/(name+'.json'))
    results=[modal.calculate({k:r[k] for k in ('mu','gamma','delta')},len(r['target'])) for r in case['rows']]
    return dict(measures=modal.compare(results,case))


class Research(unittest.TestCase):
    def test_trial_order(self):
        records={k:recompute(k) for k in ('C1','C2')}
        checks=regression.assess(records)
        self.assertEqual(len(checks),24)
        self.assertTrue(all(c['same'] for c in checks))
        # Keep count unchanged but exchange two decisions.
        r=records['C2']['measures']
        r[0]['ok'],r[1]['ok']=r[1]['ok'],r[0]['ok']
        self.assertEqual(sum(not c['same'] for c in regression.assess(records)),2)

    def test_unloaded(self):
        self.assertLess(modal.preflight()['classic_residual'],1e-10)
        for k in modal.roots(0,0,0,5):
            self.assertLess(abs(math.cos(k['value'])+1/math.cosh(k['value'])),2e-12)
        for value in [-1,float('nan'),True,1e40]:
            with self.assertRaises(ValueError):
                modal.roots(value,0,0,1)

    def test_series_intervals(self):
        self.assertEqual(series.boundary_polynomial(1,1,.8,7),series.boundary_polynomial(1,1,.8,9))
        self.assertNotEqual(series.boundary_polynomial(1,1,.8,9),series.boundary_polynomial(1,1,.8,10))
        tests=regression.scans(series.scan)
        for n,expected in [(10,[0,9,3]),(20,[9,9,9]),(30,[9,9,9])]:
            self.assertEqual([sum(t['intervals'][str(p)]=='one' for t in tests if t['n']==n)
                              for p in (n-1,n,n+1)],expected)
        row=dict(mu=2,gamma=.9,delta=0,n=39,target=[4.826015])
        result,=series.scan(dict(rows=[row],atol=5e-7))
        self.assertEqual(result['matched_degrees'],[22])
        self.assertEqual(result['unresolved'],[])

    def test_support_and_foundation(self):
        for k in [0,10]:
            params=model(left=('fixed',0),right=('fixed',0),K=k,S=10)
            z=ritz.assemble(params,18)
            for rank in range(1,4):
                w=rank*math.pi
                value=(w**4+10*w*w+k)**0.25
                r=ritz.certify(z,rank)
                self.assertTrue(r['certified'])
                self.assertLess(float(r['lo']),value)
                self.assertGreater(float(r['hi']),value)

    def test_exact_bounds_all_tip_cases(self):
        for name in ['C1','C2']:
            for r in read(ROOT/'inputs'/(name+'.json'))['rows']:
                params=[r[k] for k in ('mu','gamma','delta')]
                system=ritz.assemble(model(left=('fixed','fixed'),bodyR=params),24)
                roots=modal.roots(*params,len(r['target']))
                for i,m in enumerate(roots,1):
                    v=ritz.certify(system,i,guess=str(m['value']),radius='1e-10')
                    self.assertTrue(v['certified'])

    def test_tapered_stability(self):
        group=next(x for x in cases() if x['table']==6 and x['group']==5)
        system=ritz.assemble(group['params'],16)
        self.assertNotIn('-',ritz.signature(system,0,lower=True))
        self.assertTrue(ritz.certify(system,1,radius='1e-7')['certified'])
        self.assertFalse(ritz.certify(system,1,radius='1e-7',guess='4')['certified'])

    def test_host_receipts(self):
        ticket=dict(paper='P',claim='C',task='x',run='r',attempt=1,instance='z')
        hand=dict(**ticket,status='failed',artifacts=[],commands=[{'command':'test','exit_code':1}],
            method='record',values={},units={},evidence=[],anomalies=['test'],hypothesis='input mismatch',
            next='inspect',assumptions=[],gaps=[])
        self.assertEqual(validate_delivery(ticket,hand),'failed')
        for patch in [dict(status=''),dict(instance='z2'),dict(attempt=True),dict(commands=[{}]),
                      dict(run='q'),dict(artifacts=['A','a'])]:
            with self.assertRaises(ValueError):
                validate_delivery(ticket,{**hand,**patch})
