"""Independent endpoint identities and scope of the two-cell incompatibility proof."""
from fractions import Fraction as F
from pathlib import Path
import unittest
from src.series import boundary_polynomial
from src.dispatch import read
from src.pair import columns, minors, proof, row, on_box, I, omitted, exclude

ROOT=Path(__file__).resolve().parents[1]


def evaluate(coef,q):
    return sum(c*q**k for k,c in enumerate(coef))


def direct(p,q,t,r):
    def apply(C):
        for j in range(4,p+1):
            C.append(q*C[j-4]/(j*(j-1)*(j-2)*(j-3)))
        return (sum(c*(k*(k-1)-F(81,50)*q*k) for k,c in enumerate(C)),
                sum(c*(k*(k-1)*(k-2)+2*q) for k,c in enumerate(C)))
    a,b=apply([F(1),0,0,-F(t,6)])
    c,d=apply([0,F(1),F(r,2),0])
    return a*d-b*c


class CommonSupport(unittest.TestCase):
    def test_ideal_boundary_polynomial_and_signed_finite_springs(self):
        for p in [3,4,5,7,8,11,12,13,14,21,22,38,40,41]:
            a,b,c,d=[g for i,j,g in minors(p)]
            ideal=boundary_polynomial(2,.9,0,p)
            self.assertTrue(all(x*d[0]==y*ideal[0] for x,y in zip(ideal,d)))
            self.assertFalse(any(d[len(ideal):]))
            for q,t,r in [(F(0),3,5),(F(7),80,10),(F(542),999,77),(F(103,3),0,7)]:
                self.assertEqual(direct(p,q,t,r),sum(k*evaluate(poly,q)
                                 for k,poly in zip([1,t,r,t*r],[a,b,c,d],strict=True)))

    def test_projective_weights(self):
        w=[I(F(v),F(v)) for v in (12,-4,2,3)]
        k=on_box(w,80,None,10,None)
        for x,y in [(0,0),(999,13),(2,12000)]:
            self.assertEqual(sum(v.lo*u for v,u in zip(k,[1,y,x,x*y])),
                             sum(v.lo*u for v,u in zip(w,[1,80+x,10+y,(80+x)*(10+y)])))

    def test_tail_covers_further_degrees(self):
        for h in [F(7),F(543)]:
            base=row(40,I(h,h),10**60,tail=True)
            for p in [41,44,65]:
                for j,bound in enumerate(base):
                    self.assertTrue(bound.contains(evaluate(list(minors(p))[j][2],h)))
                for j in range(4):
                    for i,limit in enumerate(omitted(j,40,h)):
                        self.assertLessEqual(abs(evaluate(columns(40)[j][i],h)
                                             -evaluate(columns(p)[j][i],h)),limit)

    def test_undecidable_does_not_pass(self):
        u=[I(-1,1)]*4
        with self.assertRaisesRegex(ValueError,'undecided'):
            exclude([u,u,u])

    def test_certified_counts_and_presence_of_original_degrees(self):
        cert=proof(read(ROOT/'inputs/C2_pair.json'))
        self.assertEqual(cert['summary']['pairs'],1406)
        self.assertEqual(cert['summary']['methods'],{'minors':10,'linear':30})
        self.assertEqual(cert['try_third'],[5,9,12,13,14])
        self.assertIn(13,cert['try_second'])
        self.assertNotIn(38,cert['try_second'])
        self.assertNotIn(22,cert['try_third'])
