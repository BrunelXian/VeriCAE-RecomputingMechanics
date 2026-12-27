"""Finite truncation roots and continuum eigenvalues must be distinguished."""
from fractions import Fraction as Q
import unittest
from src import band,disk
from src.cases import model
from src.taylor import eval_at,prod


class TrialSpace(unittest.TestCase):
    def test_constant_properties_and_units(self):
        p=model(left=('fixed','fixed'),bodyR=(4,0,0),K=8,S=3)
        self.assertEqual(band.stability(p),'nonnegative tension')
        for n in range(1,6):
            self.assertEqual(band.bubble(p,n),[504*n**4+36*n**2+8]*n)
        self.assertEqual(band.ceiling_text(Q(16)),'2.00000000')
        self.assertEqual(band.ceiling_text(Q(17)),'2.03054319')

    def test_rank_and_compression(self):
        for p in (model(),model(left=(1,0)),model(right=(0,1)),model(left=(0,1),right=(0,1)),
                  model(S=-1,left=(10,4)),model(ab=0.5,S=-1,left=(10,10)),model(K=-1)):
            with self.assertRaises(ValueError):
                band.stability(p)
        self.assertEqual(band.stability(model(S=-1,K=5,left=(10,10))),'left slope and curvature')
        self.assertEqual(band.stability(model(S=0,left=(1,0),right=(1,0))),'nonnegative tension')

    def test_exact_screen_comparison(self):
        bound=Q(6)
        self.assertEqual(band.screen((5,6),bound),'open')
        self.assertEqual(band.screen((6,7),bound),'unresolved')
        self.assertEqual(band.screen((6+Q(1,10**80),7),bound),'excluded')


class Disk(unittest.TestCase):
    def test_shift_and_square(self):
        p=(1,3,-7,2)
        q=disk.translated(p,3,4)
        for v in (-2,1,Q(1,3)):
            self.assertEqual(eval_at(p,3+4*v)*q[0],eval_at(q,v)*eval_at(p,3))
            g=disk.graeffe(p)
            self.assertEqual(eval_at(g,v*v),eval_at(p,v)*eval_at(p,-v))

    def test_complex_pair_and_circle_contact(self):
        p=prod([25,-6,1],[-12,1])
        self.assertEqual(disk.count(p,3,5)['count'],2)
        self.assertEqual(disk.count(p,3,3)['count'],0)
        self.assertIsNone(disk.count(p,3,4)['count'])
        self.assertEqual(disk.count(p,3,10)['count'],3)
        self.assertTrue(disk.gaussian(p,3,4))
        self.assertFalse(disk.gaussian(p,3,0))

    def test_multiplicity_and_undecided(self):
        p=prod([-2,1],[-2,1])
        self.assertEqual(disk.count(p,2,1)['count'],2)
        self.assertIsNone(disk.count(p,1,1)['count'])
        self.assertIsNone(disk.gaussian(p,2,0))
        with self.assertRaises(ValueError):
            disk.count(p,2,0)


if __name__=='__main__':
    unittest.main()
