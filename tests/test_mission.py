"""Simulated worker handoffs. No model or external host is called in these tests."""
import unittest
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from src import cli,mission,study,bundle,brief
from src.hatchery import Hatchery
from src.dispatch import read,write,digest
from src.ledger import replay

ROOT=Path(__file__).resolve().parents[1]


def request(**changes):
    d=dict(paper='P1',run='R1',claim='C1',reason='test only',cost='test fixture',evidence='fixture',
           inputs={'a':[1],'b':[2]},
           tasks=[dict(id='blind',objective='blind evaluation',uses=['a'])])
    return dict(d,**changes)


def follow(**changes):
    d={'from':['blind'],'tasks':[dict(id='audit',objective='audit',uses=['b'],depends=['blind'])]}
    return request(**{**d,**changes})


class Handoff(unittest.TestCase):
    def setUp(self):
        (ROOT/'tmp').mkdir(exist_ok=True)
        self.root=Path(self.enterContext(TemporaryDirectory(dir=ROOT/'tmp')))
        self.home=mission.create(self.root,request())
        self.h=self.enterContext(Hatchery(self.home))

    def deliver(self,key='blind',**changes):
        self.tid=mission.issue(self.h,key)
        self.key=key
        self.t=read(self.home/self.tid['ticket'])
        self.out=self.home/self.t['write_scope']
        write(self.out/'raw.json',dict(observed=1))
        (self.out/'finding.md').write_text('test',encoding='utf8')
        report={k:self.t[k] for k in ('paper','claim','run','task','job','instance','attempt')}
        files=['raw.json','finding.md']
        report.update(status='done',values={'observed':1},method='test',units='m',evidence={'page':1},
                      artifacts=files,sha256={f:digest(self.out/f) for f in files},
                      gaps=[],anomalies=[],assumptions=[],hypothesis='test',next='test',
                      commands=[dict(command='no executable',exit_code=0)])
        write(self.out/'host_result.json',dict(report,**changes))
        return self.t

    def collect(self):
        return mission.collect(self.h,self.key,self.tid['instance'],'mock','simulated review')

    def test_raw_and_worker_do_not_collapse_to_other_values(self):
        import json
        self.deliver(values=dict(observed=1.0))
        worker=self.out/'host_result.json'
        raw=self.out/'raw.json'
        report=read(worker)
        before=self.h.snapshot()
        for duplicate in [False,True]:
            value='{"observed":2,"observed":1.0}' if duplicate else '{"observed":1.00000000000000001}'
            for target in ['worker','raw']:
                with self.subTest(duplicate=duplicate,target=target):
                    raw.write_text(value if target=='raw' else '{"observed":1.0}',encoding='utf8')
                    report['sha256']['raw.json']=digest(raw)
                    data=json.dumps(report)
                    if target=='worker':
                        data=data.replace('{"observed": 1.0}',value)
                    worker.write_text(data,encoding='utf8')
                    with self.assertRaisesRegex(ValueError,'duplicate JSON key|lose decimal precision'):
                        self.collect()
                    self.assertEqual(before,self.h.snapshot())
                    self.assertFalse((self.out/'delivery.json').exists())
        raw.write_text('{"observed":1.0000}',encoding='utf-8-sig')
        report['sha256']['raw.json']=digest(raw)
        worker.write_text(json.dumps(report),encoding='utf-8-sig')
        self.collect()
        self.assertEqual(self.h.result('blind')['values'],{'observed':1.0})

    def test_bad_request_is_rejected_before_any_directory_or_event(self):
        import json
        bad=self.root/'fixture.json'
        bad.write_text(json.dumps(request(run='R2')).replace('"a": [1]','"a": [0], "a": [1]'),encoding='utf8')
        with patch('sys.argv',['mission','init',str(bad),'--root',str(self.root)]):
            with self.assertRaisesRegex(ValueError,'duplicate JSON key'):
                mission.main()
        self.assertFalse((self.root/'P1/R2').exists())
        self.deliver()
        self.collect()
        before=self.h.snapshot()
        bad.write_text(json.dumps(follow()).replace('"b": [2]','"b": [2.0000000000000001]'),encoding='utf8')
        with patch('sys.argv',['mission','add',str(self.home),str(bad)]):
            with self.assertRaisesRegex(ValueError,'lose decimal precision'):
                mission.main()
        self.assertEqual(before,self.h.snapshot())

    def test_brief_contains_only_explicit_inputs(self):
        import zipfile
        t=self.deliver()
        path=self.root/'task.zip'
        self.assertEqual(brief.export(self.h,'blind',t['instance'],path)['brief']['inputs'],1)
        with zipfile.ZipFile(path) as arc:
            expected={brief.HEADER,t['ticket_path'],t['inputs'][0]['path']}
            self.assertEqual(set(arc.namelist()),expected|{bundle.MANIFEST})
            files={k:arc.read(k) for k in expected}
        files['inputs/b.json']=b'[2]'
        with self.assertRaisesRegex(ValueError,'unassigned'):
            bundle.pack(self.root/'extra.zip',files)
        self.collect()
        with self.assertRaises(ValueError):
            brief.export(self.h,'blind',t['instance'],self.root/'closed.zip')

    def test_brief_respects_attachment_lease_and_run_scope(self):
        t=self.deliver()
        self.collect()
        mission.add(self.h,follow())
        next_task=self.deliver('audit')
        instance=next_task['instance']
        a=brief.export(self.h,'audit',instance,self.root/'step2.zip')
        self.assertEqual(a['brief']['inputs'],2)
        for name,who in [(self.home/'data.zip',instance),(self.root/'data.zip',t['instance'])]:
            with self.assertRaises(ValueError):
                brief.export(self.h,'audit',who,name)
            self.assertFalse(name.exists())
        (self.home/t['write_scope']/'finding.md').write_text('changed',encoding='utf8')
        with self.assertRaises(ValueError):
            brief.export(self.h,'audit',instance,self.root/'broken.zip')
        self.assertFalse((self.root/'broken.zip').exists())

    def test_signed_evidence_triggers_followup_and_exports(self):
        self.assertEqual(study.work_ready(self.h),{'blind':'ready'})
        self.assertEqual(self.h.resolve(self.deliver()),{'a':[1]})
        with self.assertRaisesRegex(ValueError,'not received'):
            mission.add(self.h,follow())
        self.collect()
        with self.assertRaises(ValueError):
            self.collect()
        with Hatchery(self.home) as again:
            mission.add(again,follow())
            self.assertEqual(again.snapshot()['status'],{'blind':'done','audit':'ready'})
        values=self.h.resolve(self.deliver('audit'))
        self.assertEqual(set(values),{'blind','b'})
        self.assertEqual(values['blind']['delivery']['values'],dict(observed=1))
        self.collect()
        state=mission.overview(self.h)
        self.assertEqual([v['host'] for v in state['handoffs']],['mock']*2)
        self.assertFalse(state['errors'])
        archive=self.root/'audit.zip'
        bundle.export(self.home,archive)
        bundle.audit(archive)

    def test_non_worker_operators_refused(self):
        for args in [['claim',str(self.home),'blind'],['submit',str(self.home),'blind','x']]:
            with self.assertRaisesRegex(ValueError,'mission'):
                cli.main(args)
        self.assertFalse(self.h.snapshot()['attempts'])

    def test_foreign_context_cannot_create_or_extend(self):
        with self.assertRaises(ValueError):
            mission.create(self.root,request(run='foreign',inputs={'a':dict(paper='Q')}))
        self.assertFalse((self.root/'P1/foreign').exists())
        with self.assertRaises(ValueError):
            mission.add(self.h,follow(run='R2'))
        with self.assertRaises(ValueError):
            mission.add(self.h,follow(**{'from':['b']}))

    def test_failed_then_inspected_retry_invalidates_decision(self):
        self.deliver(status='failed',anomalies=['intentional'])
        self.collect()
        plan=follow()
        plan['tasks'][0].update(inspect_failed=['blind'],only_on_failure=['blind'])
        mission.add(self.h,plan)
        self.deliver('audit')
        self.collect()
        self.h.retry('blind','correct')
        self.deliver()
        self.collect()
        self.assertEqual(self.h.snapshot()['status'],{'blind':'done','audit':'skipped'})
        self.assertFalse(self.h.verify())

    def test_obsolete_host_and_superseded_reference_rejected(self):
        self.deliver()
        self.h.put('a',[3])
        with self.assertRaisesRegex(ValueError,'obsolete'):
            self.collect()
        self.deliver()
        self.collect()
        self.h.put('a',[4])
        with self.assertRaisesRegex(ValueError,'not received'):
            mission.add(self.h,follow())
        self.assertNotIn('audit',self.h.snapshot()['tasks'])
        self.assertFalse(self.h.verify())

    def test_mismatched_report_fails_closed(self):
        for changes in [dict(job='foreign'),dict(claim='foreign'),dict(values={}),dict(commands=[]),
                        dict(sha256={}),dict(attempt=True),dict(artifacts=['../x'])]:
            with self.subTest(changes=changes):
                t=self.deliver(**changes)
                with self.assertRaises(ValueError):
                    self.collect()
                self.h.recover(t['instance'])
                self.h.retry('blind','new attempt')
        self.assertFalse(self.h.verify())

    def test_worker_attachment_changed_during_collect(self):
        self.deliver()
        submit=self.h.submit
        def change(*args,**kwargs):
            (self.out/'finding.md').write_text('changed',encoding='utf8')
            return submit(*args,**kwargs)
        with patch.object(self.h,'submit',side_effect=change),self.assertRaisesRegex(ValueError,'manifest'):
            self.collect()
        self.assertEqual(self.h.snapshot()['status']['blind'],'running')
        (self.out/'finding.md').write_text('test',encoding='utf8')
        self.collect()
        self.assertFalse(self.h.verify())

    def test_previous_plan_references_checked_while_replaying(self):
        self.deliver()
        self.collect()
        mission.add(self.h,follow())
        state=self.h.snapshot()
        last=[e for e in state['events'] if e['kind']=='plan'][-1]
        last['detail']['evidence']['references']['blind']['attempt']=99
        with self.assertRaisesRegex(ValueError,'citation mismatch'):
            replay(state)

    def test_only_the_queue_spelling_can_change_on_reentry(self):
        from src import mission
        import sys
        self.deliver()
        args=[sys.executable,'-B','-E','-s','-X','utf8','-m','src.mission','collect',str(self.home.relative_to(ROOT)),
              self.key,self.tid['instance'],'mock','simulated review']
        with patch.object(sys,'orig_argv',args),patch.object(self.h,'submit',side_effect=RuntimeError('exit')):
            with self.assertRaisesRegex(RuntimeError,'exit'):
                self.collect()
        path=self.out/'delivery.json'
        sha=digest(path)
        alias=args[:]
        alias[-5]=str(self.home)
        for k,wrong in [(-5,str(self.root/'other')),(-2,'substitute'),(-1,'other'),(1,'-O')]:
            modified=alias[:]
            modified[k]=wrong
            with patch.object(sys,'orig_argv',modified),self.assertRaisesRegex(ValueError,'prior staged'):
                self.collect()
            self.assertEqual(digest(path),sha)
        with patch.object(sys,'orig_argv',alias):
            self.collect()
        state=self.h.snapshot()
        self.assertFalse(self.h.verify(state))
        rec=mission.overview(self.h)['handoffs'][0]['resumed_intake']
        self.assertTrue(rec['spelling_changed'])
        self.assertEqual(sha,rec['staged_sha256'])
        self.assertEqual(sha,digest(path))
        self.assertEqual(read(path)['commands'][0]['argv'],args)
        self.assertEqual(rec['command']['argv'],alias)
        self.assertEqual(sum(e['kind']=='done' for e in state['events']),1)
        with self.assertRaisesRegex(ValueError,'inactive'):
            self.collect()

    def test_unexplained_conflicting_staged_receipt_refused(self):
        self.deliver()
        write(self.out/'delivery.json',{})
        with self.assertRaisesRegex(ValueError,'prior staged intake'):
            self.collect()
        self.assertFalse(self.h.snapshot()['attempts'][0]['artifact'])

    def test_case_collision_is_preflighted(self):
        with self.assertRaisesRegex(ValueError,'duplicate inputs'):
            mission.create(self.root,request(run='new',inputs={'a':1,'A':2}))
        self.assertFalse((self.root/'P1/new').exists())

    def test_followup_cannot_collide_with_beam_role(self):
        case=read(ROOT/'inputs/B01.json')
        with study.create_static(self.root,case,dict(n=8,params=case['params']),'mixed') as h:
            study.work_ready(h)
            before=h.snapshot()
            plan=follow(paper=case['paper'],claim=case['claim'],run='mixed',
                        tasks=[dict(id='inspect',objective='host check',depends=['compare'])],
                        **{'from':['compare']})
            with self.assertRaisesRegex(ValueError,'incompatible beam role'):
                mission.add(h,plan)
            self.assertEqual(h.snapshot(),before)
            plan['tasks'][0]['id']='review'
            mission.add(h,plan)
            self.assertEqual(study.work_ready(h)['review'],'ready')

    def test_all_references_must_reach_each_task(self):
        self.deliver()
        self.collect()
        mission.add(self.h,follow())
        self.deliver('audit')
        self.collect()
        step=dict(id='inspect',objective='compare both',depends=['audit'])
        plan=follow(tasks=[step],**{'from':['blind','audit']})
        before=self.h.snapshot()
        with self.assertRaisesRegex(ValueError,'every citation'):
            mission.add(self.h,plan)
        self.assertEqual(self.h.snapshot(),before)
        step['depends'].append('blind')
        mission.add(self.h,plan)
        self.deliver('inspect')
        self.collect()
        self.assertEqual(set(self.h.put('b',[4])),{'audit','inspect'})
        self.assertEqual(self.h.snapshot()['status']['blind'],'done')
        self.assertFalse(self.h.verify())

    def test_changed_upstream_blocks_plan_checkout_and_collection(self):
        self.deliver()
        self.collect()
        note=self.out/'finding.md'
        original=note.read_bytes()
        def check(operation):
            before=self.h.snapshot()
            note.write_bytes(original+b' ')
            with self.assertRaisesRegex(ValueError,'artifact changed'):
                operation()
            self.assertEqual(self.h.snapshot(),before)
            note.write_bytes(original)
            self.assertFalse(self.h.verify())
        check(lambda:mission.add(self.h,follow()))
        mission.add(self.h,follow())
        check(lambda:mission.issue(self.h,'audit'))
        self.deliver('audit')
        check(self.collect)
        self.collect()
        self.assertEqual(self.h.snapshot()['status']['audit'],'done')

    def test_downstream_local_job_checks_worker_attachment_before_staging(self):
        self.deliver()
        self.collect()
        self.h.plan([study.step('local','limits','preflight',[],['blind'])],'test')
        t=study.claim_task(self.h,'local')
        out=self.home/t['write_scope']
        note=self.out/'finding.md'
        data=note.read_bytes()
        note.write_bytes(data+b' ')
        with self.assertRaisesRegex(ValueError,'artifact changed'):
            study.work(self.h,t)
        self.assertFalse(list(out.iterdir()))
        note.write_bytes(data)
        study.work(self.h,t)
        self.assertFalse(self.h.verify())

    def test_previously_staged_local_result_can_be_submitted(self):
        self.h.plan([study.step('local','limits','preflight')],'test')
        t=study.claim_task(self.h,'local')
        with patch.object(self.h,'submit',side_effect=OSError('test only')),self.assertRaises(OSError):
            study.work(self.h,t)
        with self.assertRaisesRegex(ValueError,'staged delivery'):
            study.work(self.h,t)
        self.h.submit(t['task'],t['instance'])
        self.assertEqual(self.h.snapshot()['status']['local'],'done')
        self.assertFalse(self.h.verify())
