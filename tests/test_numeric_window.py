"""Spectral unit, root-order and decision audits plus independent field bounds."""
import unittest
from tempfile import TemporaryDirectory
from pathlib import Path
from fractions import Fraction as F
from src import study,units,modal,cli
from src.dispatch import read,write,digest,now,read_numeric
from src.spectral_window import judge
from src.enclosure import Interval
from src.thermometry import corners,values,direct,compare
from src.shape_tail import solve,loss,tail,K

ROOT=Path(__file__).resolve().parents[1]


class PrintWindow(unittest.TestCase):
    def setUp(self):
        (ROOT/'tmp').mkdir(exist_ok=True)
        self.base=Path(self.enterContext(TemporaryDirectory(dir=ROOT/'tmp')))
        self.protocol=read(ROOT/'inputs/C1.json')

    def test_ambiguous_declaration(self):
        for field in ['reference','statement','checks']:
            for words in ['f (Hz)','Omega']:
                case=dict(self.protocol,**{field:words})
                del case['observable']
                with self.assertRaisesRegex(ValueError,'explicit observable'):
                    units.spectrum(case)
                case['units']=dict(mu='1',gamma='1',delta='1',target='1')
                with self.assertRaises(ValueError):
                    units.spectrum(case)

    def test_opposite_rounding_counterexamples(self):
        for mu,t,truth in [(1.05443146765464,1.234568,False),(1.05443565589416,1.234567,True)]:
            params=dict(mu=mu,gamma=0,delta=0)
            raw=modal.calculate(params,1)
            case=dict(atol=5e-7,rtol=0,rows=[dict(**params,target=[t],n=6)])
            r,=modal.compare([raw],case)
            self.assertNotEqual(abs(raw['roots'][0]['value']-t)<=5e-7,truth)
            self.assertIs(r['ok'],truth)
            a,b=map(F,r['window'])
            c=r['certificate']
            self.assertTrue(c['certified'])
            self.assertEqual(F(c['hi'])-F(c['lo']),F(2,10**18))
            self.assertEqual(judge(F(c['lo']),F(c['hi']),a,b),'inside' if truth else 'above')

    def test_overlap_not_a_success(self):
        self.assertEqual(judge(1,3,2,4),'uncertain')
        self.assertEqual(judge(1,3,1,3),'inside')
        self.assertEqual(judge(1,3,3,4),'uncertain')
        self.assertEqual(judge(1,3,4,7),'below')

    def test_wrong_ordinal_not_certified_by_its_own_label(self):
        p=dict(mu=1,gamma=1,delta=.4)
        raw=modal.calculate(p,2)
        raw.pop('check')
        raw.pop('check_delta')
        raw['roots']=[dict(raw['roots'][1],mode=1)]
        with self.assertRaisesRegex(ArithmeticError,'index'):
            modal.verify_ordinals([raw],[dict(params=p,modes=1)])

    def test_new_metadata_needs_structured_declarations(self):
        basic=dict(rows=self.protocol['rows'],atol=5e-7,rtol=0,source='Table of f [Hz]')
        with self.assertRaisesRegex(ValueError,'explicit observable'):
            units.spectrum(basic)
        with self.assertRaisesRegex(ValueError,'units'):
            units.spectrum(dict(basic,observable='sqrt(Omega)'))
        self.assertTrue(units.spectrum(dict(basic,source='Published table',observable='sqrt(Omega)',
                                           units=dict(mu='1',gamma='1',delta='1',target='1'))))

    def test_lexeme_collision_and_ambiguous_numeric_inputs(self):
        import json
        pair=['1.0544272794323114497','1.0544272794323114697']
        self.assertEqual(float(pair[0]),float(pair[1]))
        f=self.base/'test.json'
        for token in [*pair,'1e-500','1e500','NaN','Infinity','-Infinity']:
            text=json.dumps(dict(paper='New',claim='Print',atol=5e-7,rtol=0,
                rows=[dict(mu='TOKEN',gamma=0,delta=0,n=26,target=[1.234569])]))
            f.write_text(text.replace('"TOKEN"',token),encoding='utf8')
            with self.assertRaisesRegex(ValueError,'precision'):
                cli.main(['import','spectrum',str(f),'--root',str(self.base)])
            self.assertFalse((self.base/'New').exists())
        f.write_text('{"nested":{"mu":1,"mu":2}}',encoding='utf8')
        with self.assertRaisesRegex(ValueError,'duplicate'):
            read_numeric(f)
        f.write_text('[1.0, 1.000, 0.10, 500e-9, -0.0, 1.0544272794323115]',encoding='utf-8-sig')
        self.assertEqual(read_numeric(f),read(f))

    def test_single_scan_optional_columns_are_binding(self):
        p=dict(mu=1,gamma=1,delta=.4)
        raw=modal.calculate(p,1)
        with self.assertRaisesRegex(ValueError,'difference'):
            modal._validate_row(dict(raw,check_delta=1),p,1)
        raw.pop('check')
        with self.assertRaisesRegex(ValueError,'difference'):
            modal._validate_row(raw,p,1)
        raw.pop('check_delta')
        modal._validate_row(raw,p,1)
        root=raw['roots'][0]
        for field,bad in [('Omega',root['value']),('bracket',[100,101]),('scaled_det',3),
                          ('initial',[-1,5]),('endpoint_det',[5,1]),('Omega',True),('Hz',3)]:
            with self.subTest(field=field),self.assertRaises(ValueError):
                modal._validate_row(dict(raw,roots=[dict(root,**{field:bad})]),p,1)
        raw['roots']=[dict(mode=1,value=root['value'])]
        modal.verify_ordinals([raw],[dict(params=p,modes=1)])

    def stage(self,h,task,edit):
        t=study.claim_task(h,task,'operator')
        data=study.evaluate(t['kind'],h.resolve(t))
        edit(data)
        out=h.output_directory(t)
        write(out/'raw.json',data['values'])
        identity={k:t[k] for k in ('paper','claim','run','task','attempt','instance','job')}
        write(out/'delivery.json',dict(**identity,**data,at=now(),artifacts=['raw.json'],
              commands=[dict(argv=['simulated'],exit_code=0)],
              evidence=dict(inputs=t['inputs'],raw_sha256=digest(out/'raw.json'))))
        return t['instance']

    def test_external_conflicting_measurements_rejected_before_commit(self):
        def wrong_value(r):
            root=r['values'][0]['roots'][0]
            root['value']=root['Omega']
        for task,change in [('solve',wrong_value),('compare',lambda r:r.update(status='failed')),
                            ('compare',lambda r:r['values'][0].update(ok=False))]:
            with study.create_spectrum(self.base,self.protocol) as h:
                study.work(h,study.claim_task(h,'limits'))
                if task=='compare':
                    good=self.stage(h,'solve',lambda x:None)
                    study.submit_external(h,'solve',good)
                t=self.stage(h,task,change)
                snap=h.snapshot()
                with self.assertRaises((ValueError,ArithmeticError)):
                    cli.main(['submit',str(h.base),task,t])
                self.assertEqual(h.snapshot(),snap)
                # Low-level storage of a well-formed but scientifically inconsistent
                # fixture does not turn the public audit into an endorsement.
                h.submit(task,t)
                self.assertTrue(units.audit(h))
                self.assertFalse(h.verify())


class AnalyticalBounds(unittest.TestCase):
    def test_thermal_cartesian_envelope(self):
        cert=corners()
        self.assertEqual(len(cert['corners']),8)
        for x,y,z in [(F(0),F(15),F(750)),(F(1,401),F(15)-F(1,300),F(750)+F(1,3))]:
            m=values(x,y,z)
            self.assertEqual(direct(m,318,27000),{k:m[k] for k in ('T_right','flux_left','flux_right')})
            bounds={k:v['exact'] for k,v in cert['bounds'].items()}
            results=compare(bounds,cert,m,{'T_right':'1/2','flux_left':50,'flux_right':50})
            self.assertTrue(all(v['contains_truth'] and v['encloses_box'] and v['width_ok'] is not False
                                for v in results.values()))
            bounds['h']=[str(m['h'])]*2
            h=compare(bounds,cert,m,{})['h']
            self.assertTrue(h['contains_truth'])
            self.assertFalse(h['encloses_box'])

    def test_full_tail_and_sensitivity(self):
        w=Interval(F('5.2268775'),F('5.2268785'))
        s=Interval(F('16.7677795'),F('16.7677805'))
        coarse=loss(w,s,dict(n=70,digits=36))
        self.assertGreater(coarse['moment'].lo,F('0.0096'))
        self.assertLess(coarse['independent_R'].hi,0)
        self.assertLess(coarse['initial_slope_from_R'].hi,F('16.73524'))
        self.assertLess(coarse['distance_squared'].hi,F('0.33'))
        self.assertTrue(all(x<F('1e-18') for x in tail(w,96)))
        for q in w.ends():
            for slope in s.ends():
                u,r,m,v=solve(Interval(q,q),slope,n=68,digits=32)
                for name,b in zip(('u','rotation','moment','shear'),(u,r,m,v)):
                    self.assertLessEqual(coarse[name].lo,b.hi)
                    self.assertLessEqual(b.lo,coarse[name].hi)
        with self.assertRaisesRegex(ValueError,'disk bound'):
            tail(Interval(F(8),F(8)),96)
