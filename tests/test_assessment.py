"""Cases where passing numerical comparisons do not identify the target model."""
from contextlib import redirect_stdout
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from src import cli,assessment,study
from src.dispatch import read
from src.ambiguity import observables

ROOT=Path(__file__).resolve().parents[1]


class Assessment(unittest.TestCase):
    def setUp(self):
        (ROOT/'tmp').mkdir(exist_ok=True)
        self.root=Path(self.enterContext(TemporaryDirectory(dir=ROOT/'tmp')))
        self.beam=read(ROOT/'inputs/B01.json')
        self.heat=read(ROOT/'inputs/B02.json')

    def invoke(self,h,action):
        with redirect_stdout(StringIO()) as output:
            code=cli.main([action,str(h.base)])
        return code,json.loads(output.getvalue())

    def test_thermal_blind_spot_and_intervention(self):
        for label,n,ambient,change in [('one',1,250,{'k':1}),('still',16,370,{'h':500})]:
            with self.subTest(case=label):
                p=dict(self.heat['params'],T_inf=ambient)
                target=dict(self.heat,n=n,params=p)
                with study.create_heat(self.root,target,label) as h:
                    alt=dict(p,**change)
                    h.put('model',dict(n=n,params=alt))
                    code,r=self.invoke(h,'run')
                    self.assertEqual(code,0)
                    self.assertEqual(r['compare'],'done')
                    self.assertEqual(r['_assessment']['comparisons'][0]['verdict'],'observations_only')
                    self.assertEqual(self.invoke(h,'assess')[0],1)
                    self.assertFalse(self.invoke(h,'verify')[1]['errors'])
                    if n==1:
                        self.assertAlmostEqual(observables('heat',alt)['mid']-observables('heat',p)['mid'],135)
                    h.put('model',dict(n=n,params=dict(alt,q=31500)))
                    h.put('protocol',dict(target,params=dict(p,q=31500)))
                    self.assertEqual(self.invoke(h,'run')[1]['compare'],'failed')
                    self.assertEqual(assessment.evaluate(h)['comparisons'][0]['verdict'],'numerical_failure')

    def test_matching_inertia_and_large_response(self):
        params=dict(self.beam['params'],q=1000)
        case=dict(self.beam,params=params)
        model=dict(params=dict(params,b=2.5,h=80),n=8)
        with study.create_static(self.root,case,model,'ambiguous') as h:
            result=self.invoke(h,'run')[1]['_assessment']
            row,=result['comparisons']
            self.assertEqual(row['verdict'],'observations_only')
            self.assertEqual(set(row['differences']),{'b','h'})
            self.assertGreater(row['diagnostics']['tip_over_span'],5.5)
            self.assertIn('contradicted',row['diagnostics']['warning'])
            self.assertFalse(study.react(h))

    def test_correction_does_not_erase_original_and_skips_stale(self):
        case=self.beam
        model=dict(params=dict(case['params'],b=40,h=20),n=8)
        with study.create_static(self.root,case,model,'swap') as h:
            result=self.invoke(h,'run')[1]['_assessment']
            self.assertEqual([r['verdict'] for r in result['comparisons']],['numerical_failure','matched'])
            self.assertEqual(self.invoke(h,'assess')[0],0)
            h.put('model',dict(params=case['params'],n=8))
            result=self.invoke(h,'run')[1]['_assessment']
            self.assertTrue(result['verified_against_protocol'])
            self.assertEqual([r['verdict'] for r in result['comparisons']],['matched'])

    def test_missing_numerical_output_is_never_success(self):
        with study.create_heat(self.root,self.heat,'invalid') as h:
            self.assertEqual(self.invoke(h,'assess')[0],1)
            h.put('model',dict(params=dict(self.heat['params'],k=0),n=16))
            self.assertEqual(self.invoke(h,'run')[1]['compare'],'blocked')
            self.assertEqual(self.invoke(h,'assess')[0],1)
