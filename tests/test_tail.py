"""Exact boundary checks for late positive roots and the near-collision examples."""
from fractions import Fraction as Q
from unittest import TestCase
from src.collision import critical,discriminant,value,cubic
from src.taylor import prod
from src.isolation import isolate
from src.root_tail import tail,resolve


class Window(TestCase):
    def test_tail_detects_only_strictly_greater(self):
        for p in [(-3,1),(-16,1),(0,1),(1,1),(19,)]:
            self.assertEqual(tail(p,4),0)
        self.assertEqual(tail((-17,1),4),1)
        self.assertGreater(tail(prod((-20,1),(-22,1)),4),0)

    def test_keep_original_prefix_and_expand(self):
        poly=prod((-16,1),prod((-17,1),(-300,1)))
        scale=1<<16
        prior=[[16*scale]*2]
        got,h,s=resolve(poly,[4,8,12],16,4,2,prior)
        self.assertEqual((got,h,s),([[k*scale]*2 for k in (16,17)],8,'prefix_full'))
        got,h,s=resolve(poly,[4,8,12],16,4,5,prior)
        self.assertEqual((got,h,s),([[k*scale]*2 for k in (16,17,300)],12,'empty_tail'))
        with self.assertRaisesRegex(ValueError,'not certified'):
            resolve(poly,[4,8],16,4,3,prior)
        with self.assertRaisesRegex(ValueError,'prefix'):
            resolve(poly,[4,8],16,4,3,[[15*scale]*2])

    def test_collision_is_not_a_missing_continuous_mode(self):
        lo,hi=map(Q,critical(('0.2','0.3'),36))
        self.assertEqual(hi-lo,Q(1,10**36))
        self.assertGreater(value(discriminant(),lo),0)
        self.assertLess(value(discriminant(),hi),0)
        def spectrum(x):
            p=[value(c,x) for c in cubic()]
            self.assertEqual(tail(p,20),0)
            return isolate(p,5,bits=120)
        left=spectrum(lo)
        self.assertEqual(len(left),3)
        self.assertLess(left[-2][1],left[-1][0])
        self.assertEqual(len(spectrum(hi)),1)

    def test_discriminant_not_inferred_from_display(self):
        for mu,expected in [('0.2',Q(64811,64012032000000)),('0.3',-Q(78601,64012032000000))]:
            self.assertEqual(value(discriminant(),Q(mu)),expected)
        with self.assertRaisesRegex(ValueError,'not bracketed'):
            critical(('0.1','0.2'),6)
