"""Controlled discontinuities, repeated coefficients and alternative stopping decisions."""
from fractions import Fraction as Q
import time
import unittest

from src.probe_lag import ROOT,read,compare,stop,solve,printed
from src.ordercheck import unpack

class StopProbe(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.config=read(ROOT/'inputs/C2_probe.json')
        item,=[r for r in cls.config['cases'] if r['label']=='B2']
        cls.raw=solve(item,cls.config,time.perf_counter()+40)
        cls.mode=unpack(cls.raw['scan'],2)
        cls.eps=Q(1,10**5)

    def test_fresh_solution_for_challenging_case(self):
        self.assertFalse(self.raw['scan']['notes'])
        self.assertTrue(all(i in self.mode for i in range(3,27)))
        self.assertEqual(stop(self.mode,'lag3',self.eps),(9,6))
        self.assertEqual(stop(self.mode,'lag4',self.eps),(23,19))
        self.assertLess(self.mode[7]['delta'][1],self.eps)
        self.assertEqual(self.mode[8]['delta'],(0,0))
        self.assertEqual(self.mode[9]['delta'],(0,0))
        self.assertGreater(self.mode[10]['delta'][0],4)
        results={r['rule']:r for r in compare(self.raw,self.config)
                 if r['epsilon']=='1e-5' and r['mode']==2}
        self.assertEqual(results['lag3']['printed'],'3.913422')
        self.assertEqual(results['lag4']['printed'],'4.109389')
        self.assertEqual(results['lag4']['continuous_six'],'4.109390')
        for rule in ('lag3','lag4'):
            self.assertFalse(results[rule]['within'])
        for rule in ('change2','change3','cycle2'):
            self.assertTrue(results[rule]['same_six'])
            self.assertTrue(results[rule]['within'])

    def test_missing_mode_resets_consecutive_decisions(self):
        truncated={i:v for i,v in self.mode.items() if i<10 and i!=8}
        self.assertEqual(stop(truncated,'lag3',self.eps),(None,None))
        self.assertEqual(stop(truncated,'change2',self.eps),(None,None))
        self.assertEqual(stop(truncated,'cycle2',self.eps),(None,None))

    def test_fail_closed_near_threshold_or_rounding_boundary(self):
        with self.assertRaisesRegex(ValueError,'rounding undecided'):
            printed([Q(1),Q(1000001,1000000)])
        d=dict(self.mode)
        d[7]=dict(d[7],delta=(self.eps,self.eps*2))
        for rule in ('change2','lag3','lag4'):
            with self.assertRaisesRegex(ValueError,'threshold'):
                stop(d,rule,self.eps)

if __name__=='__main__':
    unittest.main()
