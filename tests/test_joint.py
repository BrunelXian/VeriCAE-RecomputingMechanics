from fractions import Fraction as F
import unittest
from src.joint import select
from src.flexwindow import controls,enclose,safe,BASE,end,DEN,evaluate
from src.isolation import verdict


class Stopping(unittest.TestCase):
    def test_transient_threshold_later_lost(self):
        candidates={4,7,8,11,12,13,16,17,18,19,20}
        s=select(candidates,{12,16},20)
        self.assertEqual(s,dict(first=4,two=8,three=13,four=19,return_first_of_three=11,together=12,
                                last_unstable_plus_one=16))
        self.assertIsNone(select(candidates,set(),21)['last_unstable_plus_one'])
        self.assertTrue(all(v is None for v in select(set(),set(),128).values()))

    def test_missing_mode_cannot_complete_a_sequence(self):
        rule=select({4,5,7,8},set(),9)
        self.assertIsNone(rule['return_first_of_three'])
        self.assertIsNone(rule['three'])
        self.assertIsNone(rule['together'])

    def test_print_ties_and_uncertain(self):
        a=F(1,2_000_000)
        self.assertEqual(verdict((1-a,1+a),1),'support')
        self.assertEqual(verdict((1,1+a+a),1),'unresolved')
        self.assertEqual(verdict((1+a+a,1+3*a),1),'difference')

    def test_bernstein_controls_same_scale(self):
        abc=((7,-1,9),(55,87,3),(-6,2,8))
        x=F(5,7)
        u=F(2,9)
        l,r=3,19
        K=(1-u)*l+u*r
        A,B,C=(evaluate(v,x) for v in abc)
        vals=[evaluate(p,x) for p in controls(abc,l,r)]
        self.assertEqual(sum(w*v for w,v in zip(((1-u)**2,2*u*(1-u),u**2),vals)),2*(A*K**2+B*K+C))
        with self.assertRaises(ValueError):
            controls(abc,r,l)

    def test_moving_root_and_reversed_order(self):
        # P = z - (1 + K + K²); guaranteed root span [3,13].
        packed,=enclose(((-1,0),(-1,0),(-1,1)),1,3,1)
        self.assertLessEqual(packed[0],3*DEN)
        self.assertGreaterEqual(packed[1],13*DEN)
        self.assertLessEqual(packed[1]-packed[0]-10*DEN,4)
        # P changes sign at z=0 when K passes 2.
        with self.assertRaises(ArithmeticError):
            enclose(((0,0),(-1,0),(2,1)),1,3,1)

    def test_passing_endpoints_cannot_hide_internal_reversal(self):
        self.assertFalse(safe(dict(poly=[1,-4,3]),0,4))
        # K < BASE+1.5 is the only local upper constraint.
        t=dict(poly=[0,-2,2*BASE+3],group=1,mode=1,p=10,side=1)
        k,exc=end([t],1)
        self.assertEqual(k,BASE+1)
        self.assertEqual(exc[0]['K'],BASE+2)
