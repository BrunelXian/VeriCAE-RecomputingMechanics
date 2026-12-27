"""Independent checks on exact weak forms, display bins and the spectral comparison."""
from fractions import Fraction as Q
from pathlib import Path
from random import Random
import unittest
from src import mac
from src.dispatch import read
from src.wedge import radius

ROOT=Path(__file__).resolve().parents[1]


class ModalAgreement(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.data=read(ROOT/'inputs/MAC.json')['printed']
        cls.p=list(map(Q,cls.data['shape']['coefficients']))

    def test_constant_and_linear_shapes(self):
        self.assertEqual(mac.entry(0,0,'m'),Q(5,3))
        self.assertEqual(mac.entry(0,0,'a'),100+Q(800,27))
        self.assertEqual(mac.entry(1,1,'a'),1+Q(1616,27))
        self.assertEqual(mac.entry(2,2,'a'),Q(4000,27)+Q(64,81)+Q(65,27))

    def test_integer_convolution_equals_monomial_forms(self):
        rng=Random(7)
        for n,m in [(1,1),(2,3),(5,16),(17,18),(27,27),(109,7)]:
            p=[Q(rng.randint(-8,8),rng.randrange(1,10)) for _ in range(n)]
            v=[Q(rng.randint(-9,9),rng.randrange(1,12)) for _ in range(m)]
            for kind in ['m','a']:
                gram=sum(x*y*mac.entry(i,j,kind) for i,x in enumerate(p) for j,y in enumerate(v))
                self.assertEqual(gram,mac.direct_form(v,p,kind))
                self.assertEqual(gram,mac.form(p,v,kind))

    def test_center_and_display_extremes(self):
        cert=mac.sharp_frequency(self.data)
        self.assertTrue(all(Q(s)>7 for s in cert['gradient_factor_lower']))
        self.assertGreater(Q(cert['gap'][0]),Q('0.00081994'))
        for k in ['tip_rotation','tip_curvature']:
            self.assertGreater(Q(cert[k][0]),0)
        p=self.p
        h=[0]+[radius(x) for x in self.data['shape']['coefficients'][1:]]
        lo,hi=map(Q,cert['z_bounds'])
        for s in (1,-1):
            q=[x+s*y for x,y in zip(p,h)]
            self.assertEqual(mac.form(q,q,'a')/mac.form(q,q,'m'),lo if s<0 else hi)
        self.assertEqual(h[1],Q(1,2000000))

    def test_projective_invariance(self):
        p=self.p
        v=[1,17,9,-12]
        for k in ('m','a'):
            self.assertEqual(mac.loss(p,v,k),mac.loss([-y for y in p],[Q(2,3)*x for x in v],k))
        self.assertEqual(mac.loss(p,p,'m'),0)
