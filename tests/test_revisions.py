"""Tests prompted by an independent pass through repeated input revisions."""
from contextlib import redirect_stdout
from copy import deepcopy
from io import StringIO
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from src import cli,study,bundle,assessment
from src.dispatch import read,write,now,digest
from src.hatchery import has_values

ROOT=Path(__file__).resolve().parents[1]


class Revisions(unittest.TestCase):
    def setUp(self):
        (ROOT/'tmp').mkdir(exist_ok=True)
        self.root=Path(self.enterContext(TemporaryDirectory(dir=ROOT/'tmp')))
        self.case=read(ROOT/'inputs/B01.json')
        self.h=self.enterContext(study.create_static(self.root,self.case,self.model(q=1.2),'rev'))

    def model(self,**kw):
        return dict(params={**self.case['params'],**kw},n=self.case['n'])

    def run_cli(self):
        with redirect_stdout(StringIO()) as output:
            self.assertEqual(cli.main(['run',str(self.h.base)]),0)
        return json.loads(output.getvalue())

    def test_mismatch_after_diagnosis(self):
        h=self.h
        self.assertEqual(self.run_cli()['recheck'],'done')
        h.put('model',dict(self.model(),n=9),'change mesh only')
        initial=h.snapshot()
        report=self.run_cli()
        self.assertEqual(report['compare'],'failed')
        self.assertEqual(h.result('compare')['values'],{})
        self.assertTrue(all(report[k]=='skipped' for k in ('inquiry','inspect','rebuild','recheck')))
        self.assertFalse(report['_assessment']['verified_against_protocol'])
        single,=report['_assessment']['comparisons']
        self.assertEqual(single['verdict'],'no_valid_comparison')
        current=h.snapshot()
        self.assertEqual(len(current['attempts'])-len(initial['attempts']),2)
        self.assertEqual(self.run_cli(),report)
        self.assertEqual(h.snapshot(),current)
        self.assertFalse(h.verify())
        event,=[e for e in current['events'] if 'missing_values' in e['detail']]
        self.assertEqual(event['detail']['missing_values'][0]['attempt'],2)
        bad=deepcopy(current)
        bad['events'][event['id']-1]['detail']['missing_values'][0]['attempt']=1
        self.assertTrue(h.verify(bad))
        bundle.export(h.base,self.root/'test.zip')
        bundle.audit(self.root/'test.zip')
        h.put('model',self.model(E=210100),'discover real mismatch again')
        self.assertEqual(self.run_cli()['recheck'],'done')
        self.assertEqual(h.result('inquiry')['attempt'],2)
        self.assertEqual(h.result('reference')['attempt'],1)
        self.assertEqual(h.result('inquiry')['values']['branch'],'compliance')
        self.assertFalse(h.verify())

    def test_old_failed_graph_can_resume_without_modifying_original_plan(self):
        h=self.h
        study.work_ready(h)
        item=dict(study.step('inquiry','inquiry','legacy',[],['compare'],['compare']),
                  only_on_failure=['compare'])
        h.plan([item],'older release')
        # v39 claimed the branch here without imposing an additional condition.
        study.work(h,h.claim('inquiry',describe=study.describe))
        h.put('model',dict(self.model(),n=9),'mesh')
        for task in ('solve','compare'):
            study.work(h,h.claim(task,describe=study.describe))
        prev=h.snapshot()
        self.assertEqual(prev['status']['inquiry'],'ready')
        self.assertFalse(h.verify())
        self.assertEqual(self.run_cli()['inquiry'],'skipped')
        current=h.snapshot()
        self.assertEqual(current['events'][:len(prev['events'])],prev['events'])
        self.assertEqual(current['attempts'],prev['attempts'])
        self.assertEqual([e['kind'] for e in current['events'][len(prev['events']):]],
                         ['failure_guard','skipped'])
        self.assertEqual(current['tasks']['inquiry']['failure_values'],['compare'])
        self.assertFalse(h.verify())
        bundle.export(h.base,self.root/'legacy.zip')
        bundle.audit(self.root/'legacy.zip')
        h.put('model',self.model(q=1.1),'new work')
        self.assertEqual(self.run_cli()['inquiry'],'done')
        self.assertFalse(h.verify())

    def test_unexecuted_recheck_cannot_replace_actual_verdict(self):
        self.run_cli()
        h=self.h
        h.put('model',self.model(),'restore')
        h.put('protocol',dict(self.case,atol=0,rtol=0),'roundoff stress')
        report=self.run_cli()
        self.assertEqual(report['inspect'],'failed')
        self.assertEqual(report['recheck'],'blocked')
        result=report['_assessment']
        self.assertEqual([p['verdict'] for p in result['comparisons']],['numerical_failure'])
        self.assertEqual([p['status'] for p in result['pending_comparisons']],['blocked'])
        self.assertFalse(result['verified_against_protocol'])
        h.put('protocol',self.case,'reset')
        self.assertTrue(self.run_cli()['_assessment']['verified_against_protocol'])
        self.assertFalse(h.verify())

    def test_scalar_failure_does_not_bypass_structured_numerical_checks(self):
        h=self.h
        self.run_cli()
        for i,value in enumerate((0,False,'',None,[])):
            h.put('model',self.model(q=1.5+i),'fresh comparison')
            study.work(h,study.claim_task(h,'solve'))
            t=study.claim_task(h,'compare','operator')
            f=h.output_directory(t)
            write(f/'raw.json',value)
            ident={k:t[k] for k in ('paper','run','claim','task','attempt','instance','job')}
            write(f/'delivery.json',dict(**ident,**study.response(value,'fixture',{},failed=True),
                  at=now(),artifacts=['raw.json'],commands=[dict(argv=['fixture'],exit_code=1)],
                  evidence=dict(inputs=t['inputs'],raw_sha256=digest(f/'raw.json'))))
            before=h.snapshot()
            with self.assertRaises(ValueError):
                study.submit_external(h,'compare',t['instance'])
            self.assertEqual(before,h.snapshot())
            # The generic queue can hold a legacy record. The numerical audit
            # must flag that record, and no blind inquiry can consume a scalar.
            h.submit('compare',t['instance'])
            self.assertFalse(h.verify())
            self.assertEqual(study.work_ready(h)['inquiry'],'skipped')
            verdict=assessment.evaluate(h)
            self.assertEqual(verdict['field_review']['counts']['conflict'],1)
            self.assertFalse(verdict['verified_against_protocol'])

    def test_dependency_status_cannot_be_forged_with_matching_event(self):
        h=self.h
        state=h.snapshot()
        action=next(e for e in state['events'] if e['task']=='solve' and e['kind']=='ready')
        action['kind']=state['status']['solve']='blocked'
        self.assertTrue(any('dependency decision' in msg for msg in h.verify(state)))

    def test_constraints_apply_only_to_selected_failure_branches(self):
        h=self.h
        self.assertTrue(has_values(0))
        self.assertFalse(any(map(has_values,({},None,[],""))))
        self.assertEqual(assessment.evaluate(h)['comparisons'],[])
        before=h.snapshot()
        for bad in (['compare'],['compare','compare'],'compare',None):
            with self.assertRaises(ValueError):
                h.plan([dict(study.step('audit','custom','test',[],['compare'],['compare']),
                             failure_values=bad)],'failure guard requires explicit condition')
            self.assertEqual(h.snapshot(),before)

if __name__=='__main__':
    unittest.main()
