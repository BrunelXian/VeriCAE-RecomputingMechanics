"""A matching summary must not conceal inconsistent fields."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from src import assessment, beam, bundle, cli, heat, measurement as m, recheck, study
from src.dispatch import read,write,digest,now

ROOT=Path(__file__).resolve().parents[1]


class FieldChecks(unittest.TestCase):
    def setUp(self):
        (ROOT/'tmp').mkdir(exist_ok=True)
        self.root=Path(self.enterContext(TemporaryDirectory(dir=ROOT/'tmp')))
        self.case={kind:read(ROOT/'inputs'/file) for kind,file in [('beam','B01.json'),('heat','B02.json')]}

    def given(self,kind):
        case=self.case[kind]
        data=dict(model=dict(params=case['params'],n=case['n']))
        return data,study.evaluate(kind,data)

    def corrupt(self,kind,changes):
        data,answer=self.given(kind)
        m.verify(kind,data,answer)
        for path,value in changes:
            edited=deepcopy(answer)
            cur=edited
            parts=path.split('.')
            for key in parts[:-1]:
                cur=cur[int(key) if key.isdigit() else key]
            k=parts[-1]
            cur[int(k) if k.isdigit() else k]=value
            with self.subTest(path=path,kind=kind),self.assertRaises(ValueError):
                m.verify(kind,data,edited)

    def test_beam_coverage_constraints_equilibrium_and_scale(self):
        self.corrupt('beam',[
            ('units.tip','m'),('values.units.tip','m'),('values.mesh.n',9),
            ('values.mesh.elements.1.1',4),('values.mesh.clamped_dofs.1',True),
            ('values.mesh.x_mm.4',501),('values.field.3.x_mm',438.5),
            ('values.displacements.0.w_mm',0.1),('values.displacements.8.theta_rad',0.426),
            ('values.displacements.8.w_mm',4.65),('values.field.3.w_mm',2.8),
            ('values.field',[]),('values.tip',5.68),('values.residuals.max_free_force_N',1),
            ('values.loads.0.moment_Nmm',0),('values.stiffness.element_matrix_scaled.3.3',3),
            ('values.stiffness.scale_N_per_mm',15),('values.residuals.signed_root_moment_Nmm',500000),
            ('values.residuals.free_exact_zero',1),('values.residuals.moment_Nmm',2)])

    def test_heat_flux_residual_and_precision(self):
        inputs,delivery=self.given('heat')
        d=delivery['values']
        self.corrupt('heat',[
            ('units.T_right','°C'),('values.units.T_right','C'),('values.mesh.x_m.8',.101),
            ('values.free_residual_W_m2.7',1),('values.element_flux_W_m2.7',1187.5),
            ('values.temperature_K.8',d['temperature_K'][8]+1e-9),('values.max_free_residual',1),
            ('values.balance',1),('values.flux_left',-4000),('values.flux_right',3000),
            ('values.T_right',329),('values.temperature_K.0',308),('values.free_residual_W_m2',[])])
        d['mesh']['x_m'][3]=.0375
        m.verify('heat',inputs,delivery)
        case=self.case['heat']
        self.assertTrue(all(t['ok'] for t in heat.compare(d,heat.reference(case['params']),case).values()))

    def test_nominal_interpolation_and_high_mesh(self):
        for n in (1,3,10,37,2048):
            for kind in ('heat','beam'):
                params=self.case[kind]['params']
                data=dict(model=dict(n=n,params=params))
                answer=study.evaluate(kind,data)
                audit=m.verify(kind,data,answer)
                self.assertEqual(audit['nodes'],n+1)
                if kind=='beam':
                    peak=beam.compare_field(params,answer['values'])['max_abs_mm']
                    self.assertAlmostEqual(audit['predicted_midpoint_error_mm'],peak,delta=2e-14)

    def test_analytic_profiles(self):
        for kind,label,key in [('beam','formula','moment'),('heat','heat_formula','profile_K')]:
            data=dict(protocol=self.case[kind])
            ref=study.evaluate(label,data)
            m.verify(label,data,ref)
            ref['values'][key]=[0]*3 if kind=='heat' else 0
            with self.assertRaises(ValueError):
                m.verify(label,data,ref)

    def invoke(self,*args):
        with redirect_stdout(StringIO()) as out:
            rc=cli.main(list(map(str,args)))
        return rc,json.loads(out.getvalue())

    def test_revised_model_old_and_current_measures_never_mixed(self):
        with study.create_heat(self.root,self.case['heat']) as h:
            study.work_ready(h)
            h.put('model',dict(params=dict(self.case['heat']['params'],q=35000),n=16))
            self.assertEqual(study.work_ready(h)['compare'],'failed')
            result,audit=self.invoke('history',h.base)
            self.assertEqual(result,0)
            self.assertEqual(audit['counts'],{'consistent':5})
            solves=[r for r in audit['records'] if r['kind']=='heat']
            self.assertEqual([r['obsolete'] for r in solves],[True,False])
            self.assertNotEqual(solves[0]['inputs'],solves[1]['inputs'])
            self.assertEqual(self.invoke('assess',h.base)[0],1)

    def test_nearby_coordinate_convention_end_to_end(self):
        case=self.case['beam']
        model=dict(n=case['n'],params=case['params'])
        with study.create_static(self.root,case,model) as h:
            t=study.claim_task(h,'solve','operator')
            result=study.evaluate('beam',h.resolve(t))
            data=result['values']
            distance=0.0
            for _ in range(10):
                distance+=0.1
            data['mesh']['x_mm'][-1]=distance*1000
            self.assertNotEqual(data['mesh']['x_mm'][-1],1000)
            f=h.output_directory(t)
            write(f/'raw.json',data)
            ident={k:t[k] for k in ('paper','run','claim','task','attempt','instance','job')}
            write(f/'delivery.json',dict(**ident,**result,at=now(),artifacts=['raw.json'],
                  commands=[dict(argv=['coordinate fixture'],exit_code=0)],
                  evidence=dict(inputs=t['inputs'],raw_sha256=digest(f/'raw.json'))))
            study.submit_external(h,t['task'],t['instance'])
            for op in ('run','verify','assess','history'):
                self.assertEqual(self.invoke(op,h.base)[0],0)
            summary=bundle.export(h.base,self.root/'roundoff.zip')
            self.assertEqual(summary['measurements']['counts'],{'consistent':3})
            data['mesh']['x_mm'][-1]=1000.001
            with self.assertRaises(ValueError):
                beam.compare_field(case['params'],data)

    def test_public_submit_and_audit_of_legacy_corruption(self):
        # Simulate a contradictory result saved by an older adapter, using only
        # normal claim/submit semantics. Preserve both revisions in the archive.
        with study.create_heat(self.root,self.case['heat']) as h:
            t=study.claim_task(h,'solve','operator')
            result=study.evaluate('heat',h.resolve(t))
            result['values']['free_residual_W_m2'][7]=1
            f=h.output_directory(t)
            write(f/'raw.json',result['values'])
            ident={k:t[k] for k in ('paper','run','claim','task','attempt','instance','job')}
            write(f/'delivery.json',dict(**ident,**result,at=now(),artifacts=['raw.json'],
                  commands=[dict(argv=['fixture'],exit_code=0)],
                  evidence=dict(inputs=t['inputs'],raw_sha256=digest(f/'raw.json'))))
            snap=h.snapshot()
            with self.assertRaisesRegex(ValueError,'residual'):
                study.submit_external(h,t['task'],t['instance'])
            self.assertEqual(h.snapshot(),snap)
            h.submit('solve',t['instance'])
            study.work_ready(h)
            self.assertFalse(h.verify())
            self.assertEqual(h.snapshot()['status']['compare'],'done')
            self.assertFalse(assessment.evaluate(h)['verified_against_protocol'])
            self.assertEqual(self.invoke('assess',h.base)[0],1)
            self.assertEqual(self.invoke('verify',h.base)[0],1)
            h.put('model',dict(params=dict(self.case['heat']['params'],q=30000.0),n=16))
            study.work_ready(h)
            self.assertEqual(self.invoke('verify',h.base)[0],0)
            self.assertEqual(self.invoke('assess',h.base)[0],0)
            rc,history=self.invoke('history',h.base)
            self.assertEqual(rc,1)
            self.assertEqual(history['counts'],{'consistent':4,'conflict':1})
            self.assertTrue(history['records'][0]['obsolete'])
            report=bundle.export(h.base,self.root/'old.zip')
            self.assertEqual(report['measurements']['problems'],history['problems'])
            self.assertEqual(bundle.audit(self.root/'old.zip')['measurements'],report['measurements'])
