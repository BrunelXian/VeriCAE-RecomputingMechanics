"""A wrong label shared by two calculations is still a wrong label."""
from copy import deepcopy
from contextlib import redirect_stdout
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
import io
from src import cli,study,units,modal
from src.dispatch import read,write
from src.hatchery import Hatchery

ROOT=Path(__file__).resolve().parents[1]


class UnitContracts(unittest.TestCase):
    def setUp(self):
        (ROOT/'tmp').mkdir(exist_ok=True)
        self.root=Path(self.enterContext(TemporaryDirectory(dir=ROOT/'tmp')))
        self.beam=read(ROOT/'inputs/B01.json')
        self.heat=read(ROOT/'inputs/B02.json')
        self.si=deepcopy(self.beam)
        self.si['params'].update(L=1,b=.02,h=.04,E=210000000000,q=1000)
        self.si['units'].update(L='m',b='m',h='m',E='Pa',q='N/m')

    def invoke(self,*args):
        with redirect_stdout(io.StringIO()):
            return cli.main(list(map(str,args)))

    def test_same_beam_in_metres_cannot_pass_an_mm_contract(self):
        write(self.root/'metric.json',self.si)
        with self.assertRaisesRegex(ValueError,'units'):
            self.invoke('import','beam',self.root/'metric.json','--root',self.root,'--run','bad')
        self.assertFalse((self.root/'B01').exists())
        with self.assertRaisesRegex(ValueError,'units'):
            study.evaluate('formula',dict(protocol=self.si))

    def test_frequency_protocol_refuses_hz_and_foreign_observables(self):
        data=read(ROOT/'inputs/C1.json')
        for i,fields in enumerate([dict(units=dict(target='Hz'),observable='frequency f [Hz]'),
                            dict(observable='Omega'),dict(constraints='pinned'),dict(error='relative'),
                            dict(units='Hz'),dict(units=dict(mu='1',delta='1',gamma='1',target='rad/s'))]):
            case=dict(data,**fields)
            file=self.root/(str(i)+'.json')
            write(file,case)
            with self.assertRaises(ValueError):
                self.invoke('import','spectrum',file,'--root',self.root,'--run','wrong')
        self.assertFalse((self.root/'P01').exists())

    def test_frequency_rows_are_explicit_and_finite(self):
        case=read(ROOT/'inputs/C1.json')
        for change in [dict(target=[]),dict(mu=True),dict(gamma=float('inf')),dict(delta=-1),
                       dict(n=False),dict(extension=1),dict(target=[10,9]),dict(target=[True]),
                       dict(target=[1e30],units='Hz'),dict(tip_mass=2),dict(target=[1]*11)]:
            with self.assertRaises(ValueError):
                units.spectrum(dict(case,rows=[dict(case['rows'][0],**change)]))
        with self.assertRaises(ValueError):
            units.spectrum(dict(case,rtol=1e308))
        with self.assertRaises(ValueError):
            units.spectrum(dict(case,atol=10**1000))

    def test_spectrum_accepts_fixed_cases_and_rejects_wrong_declarations(self):
        for key,expected in [('C1','done'),('C2','failed')]:
            case=read(ROOT/f'inputs/{key}.json')
            if key=='C2':
                case.update(units=dict(mu='1',gamma='1',delta='1',target='dimensionless'),observable='sqrt(Omega)')
            with study.create_spectrum(self.root,case,key) as h:
                self.assertEqual(study.work_ready(h)['compare'],expected)
                self.assertEqual(self.invoke('verify',h.base),0)
                new=dict(case,observable='Hz')
                before=h.snapshot()
                write(self.root/(key+'.json'),new)
                with self.assertRaises(ValueError):
                    self.invoke('revise',h.base,'protocol',self.root/(key+'.json'),'test')
                self.assertEqual(before,h.snapshot())
                h.put('protocol',new)
                self.assertEqual(self.invoke('verify',h.base),1)
                self.assertEqual(study.work_ready(h)['compare'],'failed')
                self.assertIn('dimensionless',str(h.result('compare')['anomalies']))

    def test_spectrum_cannot_relabel_or_reorder_raw_modes(self):
        case=read(ROOT/'inputs/C1.json')
        for field,value in [('units','Hz'),('observable','Omega'),('mode',2),('value',-7)]:
            results=[modal.calculate(**r) for r in units.spectrum(case)]
            item=results[0] if field in results[0] else results[0]['roots'][0]
            item[field]=value
            with self.assertRaises(ValueError):
                modal.compare(results,case)

    def test_all_quantity_labels_and_aliases(self):
        for mode,data in [('beam',self.beam),('heat',self.heat)]:
            d=deepcopy(data)
            d['units']={k:units.spelling(v) for k,v in d['units'].items()}
            with study.create_heat(self.root,d,'metric') if mode=='heat' else study.create_static(
                self.root,d,dict(params=d['params'],n=d['n'],units=d['units']),'metric') as h:
                self.assertEqual(study.work_ready(h)['compare'],'done')
                self.assertFalse(units.audit(h))
            for k in d['units']:
                for bad in ('incompatible',None):
                    a=deepcopy(d)
                    if bad:
                        a['units'][k]=bad
                    else:
                        a['units'].pop(k)
                    with self.subTest(mode=mode,key=k,unit=bad):
                        with self.assertRaisesRegex(ValueError,'units'):
                            units.validate(mode,a)

    def test_cli_revise_validates_before_invalidating(self):
        with study.create_static(self.root,self.beam,dict(params=self.beam['params'],n=8),'a') as h:
            original=study.work_ready(h)
            snap=h.snapshot()
            write(self.root/'bad.json',self.si)
            for key in ('protocol','model'):
                with self.assertRaisesRegex(ValueError,'units'):
                    self.invoke('revise',h.base,key,self.root/'bad.json','replace')
                self.assertEqual(h.snapshot(),snap)
            self.assertEqual(original['compare'],'done')

    def test_raw_protocol_change_fails_in_physics_adapter(self):
        # A generic queue can store arbitrary inputs. Workers must reject them.
        with study.create_static(self.root,self.beam,dict(params=self.beam['params'],n=8),'a') as h:
            study.work_ready(h)
            h.put('protocol',self.si)
            status=study.work_ready(h)
            self.assertEqual((status['reference'],status['compare']),('failed','blocked'))
            self.assertIn('units',h.result('reference')['anomalies'][0])
            self.assertEqual(self.invoke('verify',h.base),1)
            self.assertFalse(h.verify())  # physical data issue, not filesystem corruption

    def test_thermal_sources_and_models_checked(self):
        d=deepcopy(self.heat)
        d['units']['q']='kW/m³'
        with self.assertRaisesRegex(ValueError,'units'):
            study.create_heat(self.root,d)
        with study.create_heat(self.root,self.heat,'valid') as h:
            study.work_ready(h)
            h.put('model',dict(params=d['params'],n=d['n'],units=d['units']))
            self.assertEqual(study.work_ready(h)['solve'],'failed')
            self.assertEqual(h.snapshot()['status']['compare'],'blocked')
            self.assertEqual(self.invoke('verify',h.base),1)

    def test_equal_wrong_output_labels_are_not_accepted(self):
        p=self.beam['params']
        a=study.evaluate('formula',{'protocol':self.beam})
        b=study.evaluate('beam',{'model':dict(params=p,n=8)})
        for d in (a,b):
            d['values']['units']['tip']='m'
        with self.assertRaisesRegex(ValueError,'units'):
            study.contrast(dict(reference={'delivery':a},solve={'delivery':b},protocol=self.beam))

    def test_empty_custom_model_never_falls_back(self):
        for i,value in enumerate([None,{},False,[],0,'']):
            path=self.root/f'model{i}.json'
            write(path,value)
            with self.assertRaises(ValueError):
                self.invoke('import','beam',ROOT/'inputs/B01.json','--model',path,'--root',self.root)
        self.assertFalse((self.root/'B01').exists())

    def test_mesh_revision_cannot_endorse_stale_grid(self):
        with study.create_static(self.root,self.beam,dict(params=self.beam['params'],n=8),'a') as h:
            study.work_ready(h)
            snap=h.snapshot()
            for i,n in enumerate([0,1.0,True,2049]):
                f=self.root/f'mesh{i}.json'
                write(f,dict(self.beam,n=n))
                with self.assertRaisesRegex(ValueError,'mesh'):
                    self.invoke('revise',h.base,'protocol',f,'bad n')
            self.assertEqual(h.snapshot(),snap)
            h.put('protocol',dict(self.beam,n=1))
            self.assertEqual(study.work_ready(h)['compare'],'failed')
            self.assertIn('mesh mismatch',h.result('compare')['anomalies'][0])
            self.assertFalse(study.react(h))
            self.assertEqual(self.invoke('verify',h.base),1)
            h.put('model',dict(params=self.beam['params'],n=1))
            self.assertEqual(study.work_ready(h)['compare'],'done')
            self.assertEqual(self.invoke('verify',h.base),0)
            self.assertEqual(h.result('solve')['values']['mesh']['n'],1)

    def test_unsupported_boundary_and_extra_fields(self):
        for kind,protocol in [('beam',self.beam),('heat',self.heat)]:
            for changes in [{'constraints':'free'},{'domain':'paper'},{'hinge':True},{'n':-1}]:
                with self.subTest(kind=kind,changes=changes),self.assertRaises(ValueError):
                    units.validate(kind,dict(protocol,**changes))
