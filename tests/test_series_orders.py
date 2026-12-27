"""Integer isolation, recurrence equivalence, and direct boundary substitution."""
from fractions import Fraction as Q
import random
import unittest

from src.cases import model
from src.isolation import isolate,verdict,bounds,integers,distance
from src.taylor import prod,Expansion,direct_wedge,eval_at
from src.series import boundary_polynomial
from src.tabledata import groups
from src.wedge import inputs,mode
from src.penalty import substitute


class ExactRoots(unittest.TestCase):
    def test_quadratic_and_boundaries(self):
        roots=isolate((2,-3,1),4,horizon=1)
        self.assertEqual(roots,[(1,1),(2,2)])
        self.assertEqual(isolate((0,0,-1,1),5,horizon=0),[(1,1)])
        self.assertEqual(isolate((1,0,1),3),[])
        self.assertEqual(isolate((0,1),1),[])
        self.assertEqual(isolate((3,),1),[])
        with self.assertRaises(ArithmeticError):
            isolate((0,0),1)
        with self.assertRaises(ArithmeticError):
            isolate((1,-2,1),1)
        with self.assertRaises(ArithmeticError):
            isolate((1,-6,9),1,depth=36)

    def test_random_known_roots_ranked(self):
        rnd=random.Random(1175)
        for _ in range(30):
            roots=sorted(set([Q(rnd.randint(-500,900),rnd.randint(1,19)) for _ in range(9)]+[Q(0),Q(256)]))
            p=(1,0,2)
            for x in roots:
                p=prod(p,(-x,1))
            expected=[r for r in roots if 0<r<=256]
            actual=isolate(p,30,horizon=8)
            self.assertEqual(len(actual),len(expected))
            for pair,x in zip(actual,expected):
                a,b=pair
                self.assertTrue(a<=x<=b)
                self.assertLessEqual(b-a,Q(1,2**48))
                self.assertLessEqual(eval_at(p,a)*eval_at(p,b),0)
            self.assertEqual(isolate(p,3,horizon=8),actual[:3])

    def test_bounds_round_out(self):
        for r in (Q(2,7),Q(16),Q(2**88,7),Q(1,10**18)):
            for v,power in (('z',1),('Omega',2),('lambda',4)):
                a,b=bounds((r,r),v)
                self.assertTrue(a**power<=r<=b**power)
                self.assertLessEqual(b-a,Q(1,10**24))
        self.assertEqual(distance((1,3),(2,4)),(0,3))
        self.assertEqual(distance((1,2),(3,5)),(1,4))

    def test_truncated_uniform_determinant(self):
        for g in groups()[:6]:
            m=Expansion(g['params'])
            for p,det,_ in m.determinants(m.columns(50)):
                other=boundary_polynomial(*g['params']['bodyR'],degree=p)
                self.assertEqual(integers(det),other)

    def test_table1_higher_mode_not_displaced(self):
        g=groups()[0]
        m=Expansion(g['params'])
        table={p:isolate(d,3) for p,d,_ in m.determinants(m.columns(11),9)}
        self.assertEqual(len(table[9]),2)
        self.assertEqual(len(table[10]),3)
        self.assertEqual(verdict(bounds(table[10][-1],'lambda'),'5.095397'),'support')

    def test_wedge_direct_recursion_and_boundary(self):
        m=Expansion(inputs())
        cols=m.columns(26)
        self.assertEqual(cols,direct_wedge(26))
        self.assertEqual(cols[1][5],(Q(1333,21870),Q(1,120)))
        p,d,rows=next(m.determinants(cols,26))
        self.assertEqual(len(d),14)
        self.assertAlmostEqual(float(d[-1]*10**46),-3.54967938078407,places=13)
        roots=isolate(d,3,bits=100)
        root=roots[0]
        ref=['1']*27
        a=mode(cols,rows,root,ref)
        self.assertLess(max(map(float,a['bc_abs_upper'].values())),1e-22)

    def test_steep_taper_increment_formula(self):
        # Singular point X=-1. Independent integration in t=1+X (ode_review).
        m=Expansion(model(ab=2,ah=2,right=('fixed','fixed'),bodyL=('1/5',0,0)))
        a,b=m.columns(32)
        for k in range(4,33):
            self.assertEqual(a[k][1],(-1)**k*Q(11-13*k,360))
            self.assertEqual((b[k]+(0,))[1],(-1)**k*Q(4-k,120))
        dets={p:d for p,d,_ in m.determinants((a,b))}
        # A clamp orders M,V as Y',Y. The independent derivation uses Y,Y'.
        self.assertEqual(dets[3][0],-1)
        for k in range(5,33):
            self.assertEqual(dets[k-1][1]-dets[k][1],(-1)**k*Q(10*k*k-12*k+11,360))

    def test_finite_support_does_not_mutate_reference(self):
        g=groups()[0]
        self.assertEqual(substitute(g,'trans')['params']['left'],[10**9,'fixed'])
        self.assertEqual(g['params']['left'],['fixed','fixed'])


if __name__=='__main__':
    unittest.main()
