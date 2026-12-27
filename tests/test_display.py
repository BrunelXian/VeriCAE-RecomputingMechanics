"""Pin the requested decimal resolution, tie rule, and uncertainty propagation."""
from fractions import Fraction as Q
from decimal import Decimal, localcontext
import unittest
from src.display import scaled, estimate, confirmed
from src.display_audit import describe


class DisplayTest(unittest.TestCase):
    def test_legacy_witness(self):
        pair=(Q(1027347406676808350384923,250000000000000000000000),
              Q(513673703338404175198711,125000000000000000000000))
        x=describe(pair,'4.109389626707234')
        self.assertTrue(x['known_16'] and x['mid_changed'])
        self.assertEqual(confirmed(pair),'4.109389626707233')
        self.assertTrue(all(round(q*10**6)==4109390 for q in pair))

    def test_endpoints_cross_rounding_step(self):
        row=estimate(['4.109388499','4.109388501'],digits=7)
        self.assertEqual(row,dict(text='4.10939',nearest='4.109388',places=5,certain=False))
        self.assertFalse(estimate([Q(0),Q(1)])['certain'])
        self.assertEqual(confirmed([Q(0),Q(1)]),'[0, 1]')

    def test_ties_and_zero(self):
        for x,expected in [('0.125','0.12'),('0.135','0.14'),('12.5','12'),('995','1000')]:
            self.assertEqual(estimate([x,x],2)['text'],expected)
        self.assertEqual(confirmed((0,0)),'0')
        self.assertEqual(confirmed(None),'')
        self.assertEqual(scaled(-5,3),'-0.005')
        self.assertEqual(scaled(-8,-2),'-800')

    def test_exact_decimal_reference(self):
        with localcontext() as c:
            c.prec=140
            for i in (-50,-13,-1,0,3,15,40):
                for factor in [1,10,91,713,5071,99999]:
                    v=Q(factor,37)*Q(10)**i
                    x=Decimal(v.numerator)/Decimal(v.denominator)
                    for k in (1,4,16,34,60):
                        expected=x.quantize(Decimal(1).scaleb(x.adjusted()-k+1))
                        d=estimate((v,v),k)
                        self.assertTrue(d['certain'])
                        self.assertEqual(Decimal(d['text']),expected)

    def test_corrupt_intervals_and_precision(self):
        for pair in ((1,0),(-1,2)):
            with self.assertRaises(ValueError):
                estimate(pair)
        for n in (True,1.0,0,-2,61):
            with self.assertRaises(ValueError):
                estimate((1,1),n)
