"""Independent algebra checks on claim inventories, inertial witnesses and graph readings."""
from copy import deepcopy
from fractions import Fraction as Q
from random import Random
import unittest
from src import catalog, inertial as terminal, radiuscheck as radius


class Certificates(unittest.TestCase):
    def test_endpoint_mass_inclusion_and_isolation(self):
        original=deepcopy(terminal.blank(12))
        for s in (-1,1):
            mass=terminal.system(Q(2),s*Q(1,2),Q(1,8),12)['M']
            for i,row in enumerate(mass):
                for j,x in enumerate(row):
                    self.assertEqual(x-original['M'][i][j],
                                     {(0,0):2,(1,0):s*Q(1,2),(1,1):Q(1,8)}.get((i,j),0))
            self.assertEqual(terminal.blank(12),original)
        for negative in [(-1,0,0),(0,0,-1),(1,Q(51,100),Q(1,4))]:
            with self.assertRaisesRegex(ValueError,'not PSD'):
                terminal.system(*negative,12)

    def test_first_mode_exclusion(self):
        t,h=Q('1.616402'),Q(1,2000000)
        row=dict(name='A0',target=str(t),low='1.61639966015593',high='1.61639966015594',passed='0')
        def test(r):
            return terminal.check_window((Q(1,5),0,0),r,1,t,h,[16,24])
        self.assertEqual(test(row)['passed'],0)
        with self.assertRaisesRegex(ValueError,'rounding disagreement'):
            test(dict(row,passed='1'))
        with self.assertRaisesRegex(ValueError,'cannot decide'):
            test(dict(row,high=str(t)))

    def test_matrix_rounding_is_ordered(self):
        r=Random(655)
        for _ in range(45):
            v=tuple(Q(r.randrange(-60,60),7) for i in range(3))
            for upper in (True,False):
                order=(1 if upper else -1)
                a,b,c=[(x-y)*order for x,y in zip(radius.floor_triple(v,upper),v)]
                self.assertGreater(min(a,c,a*c-b*b),0)
                self.assertLess(max(a,c),Q(3,radius.SCALE))

    def test_condensation_and_bernstein(self):
        with self.assertRaises(ValueError):
            radius.condensed_curve((0,1,1))
        s=radius.condensed_curve((Q(2),Q(-7),Q(3)))
        t=radius.condensed_curve((Q(7),Q(2),Q(-9)))
        q=Q(3,7)
        poly=radius.cross(s,t,q)
        aa,bb,cc=radius.controls(poly,Q(2),Q(7))
        d,e,f=radius.controls(poly,Q(2),None)
        for i in range(101):
            u=Q(i,100)
            x=2+u*5
            self.assertEqual(radius.at(s,x),49/(2+x)-3)
            expected=(radius.at(s,x)-radius.at(t,x)-q)*(s[2]+x)*(t[2]+x)
            self.assertEqual(expected,aa*(1-u)**2+2*bb*u*(1-u)+cc*u**2)
            self.assertEqual(expected,d+(x-2)*(e+(x-2)*f))

    def test_catalog_rejects_omitted_roles_and_unexplained_absences(self):
        claim=dict(key='X',title='title',domain='benchmark',location='lab',scope='test',
                   interpretation='test',limits='none',status='fixture',
                   chain={k:['file.json'] for k in catalog.ROLES})
        hashes={'file.json':'c'*64}
        index=dict(schema=1,claims=[claim],files=hashes)
        self.assertEqual(catalog.check(index,hashes),[claim])
        for bad in [dict(index,claims=[claim,claim]),dict(index,files={}),
                    dict(index,files=dict(hashes,excess='a'*64))]:
            with self.assertRaises(ValueError):
                catalog.check(bad,hashes)
        with self.assertRaisesRegex(ValueError,'unmatched'):
            catalog.check(index,{'file.json':'d'*64})
        del claim['chain']['review']
        with self.assertRaisesRegex(ValueError,'missing role'):
            catalog.check(index,hashes)
        claim['chain']['review']=[]
        with self.assertRaisesRegex(ValueError,'unexplained'):
            catalog.check(index,hashes)
        claim['missing']={'review':'not received'}
        self.assertEqual(catalog.check(index,hashes),[claim])
        with self.assertRaisesRegex(ValueError,'not indexed'):
            catalog.check(index,hashes,'Y')
