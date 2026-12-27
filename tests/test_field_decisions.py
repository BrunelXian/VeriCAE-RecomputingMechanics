import unittest
from src.fieldcheck import stats,parse,crosscheck
from src.newedge import axes,origin
from src.surface import coordinates


class Fields(unittest.TestCase):
    def test_grid_preserves_the_larger_axis_while_descending(self):
        f={(i,j):100-i*8-j*20 for i in range(3) for j in range(3)}
        result=stats('6A',2,f)
        self.assertEqual(result['average_order'],'y')
        self.assertTrue(all(v['counts']['expected']==6 for v in result['axis']))
        self.assertEqual([v['y'] for v in result['local']],[4,4])
        reverse=stats('6A',2,{k:1_000-v for k,v in f.items()})
        self.assertTrue(all(v['counts']['opposite']==6 for v in reverse['axis']))

    def test_interval_contacts_stay_ambiguous(self):
        f={(0,0):100,(1,0):98,(0,1):106,(1,1):104}
        result=stats('4A',1,f)
        self.assertEqual(result['axis'][0]['counts']['overlap'],2)
        self.assertEqual(result['average_order'],'?')
        self.assertEqual(result['local'][0]['cells'],['?'])

    def test_zero_mass_is_an_exact_invariance(self):
        f={(0,0):100,(1,0):90,(0,1):101,(1,1):87}
        r=stats('5',1,f)
        self.assertEqual(r['axis'][1]['counts']['flat'],1)
        f[0,1]=103
        with self.assertRaises(ValueError):
            stats('5',1,f)

    def test_signed_pivots_and_width(self):
        line=[0,0,'0.9999999999','1.0000000001',2,'+++','+++','-++']
        self.assertEqual(parse('4A',line),10**10)
        for index,new in ((2,'0.9999999998'),(3,'1.00000000011'),(4,3),(5,'-++'),(6,'++-'),(7,'+++')):
            changed=line.copy()
            changed[index]=new
            with self.assertRaises(ValueError):
                parse('4A',changed)

    def test_log_boundaries_and_overlap(self):
        for i in (0,1,10,50,100):
            self.assertEqual(axes(i+10,i+10),coordinates('6A',i,i))
        self.assertNotEqual(axes(0,0),coordinates('6A',0,0))
        two={(k,50):(k,'source') for k in range(101)}
        three={(50,k):(k+2,'source') for k in range(101)}
        data={'2':two,'3':three}
        self.assertTrue(all(r['overlap'] for r in crosscheck(data,10)))
        three[50,18]=(21,'changed')
        self.assertEqual(sum(not r['overlap'] for r in crosscheck(data,10)),1)
