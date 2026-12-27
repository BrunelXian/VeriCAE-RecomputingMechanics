"""Replaced research evidence must be reconsidered, without changing the original plan."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from src.hatchery import Hatchery
from src import mission,brief,bundle
from src.dispatch import read,write,digest
from src.ledger import replay


class Renewal(unittest.TestCase):
    def setUp(self):
        top=Path(__file__).resolve().parents[1]/'tmp'
        top.mkdir(exist_ok=True)
        self.root=Path(self.enterContext(TemporaryDirectory(dir=top)))
        self.context=dict(paper='P1',run='measure',claim='field')
        req=dict(self.context,reason='first measurement',cost='two readings',evidence='protocol',
                 inputs={'left':8,'right':3},tasks=[dict(id=k,objective=k,uses=[v])
                                for k,v in [('A','left'),('B','right')]])
        self.base=mission.create(self.root,req)
        self.h=self.enterContext(Hatchery(self.base))

    def give(self,name,value,status='done',renew=None):
        notice=mission.issue(self.h,name,renew=renew)
        t=read(self.base/notice['ticket'])
        out=self.base/t['write_scope']
        observed=dict(delta=value)
        write(out/'raw.json',observed)
        result={k:t[k] for k in ('paper','claim','run','task','job','attempt','instance')}
        result.update(status=status,values=observed,method='fixture',units='1',evidence='fixture',
                 artifacts=['raw.json'],sha256={'raw.json':digest(out/'raw.json')},gaps=[],
                 anomalies=[],assumptions=[],hypothesis='fixture',next='fixture',
                 commands=[dict(command='test fixture only',exit_code=None)])
        write(out/'host_result.json',result)
        if name=='check':
            target=self.root/(t['instance']+'.zip')
            brief.export(self.h,name,t['instance'],target)
            self.assertEqual(bundle.audit(target)['brief']['inputs'],len(t['inputs']))
        mission.collect(self.h,name,t['instance'],'mock','simulation')
        return t

    def follow(self,refs,**changes):
        req=dict(self.context,reason='unexpected departure',cost='one check',evidence='large measured value',
                 tasks=[dict(id='check',objective='explain delta=8',depends=refs,**changes)])
        mission.add(self.h,dict(req,**{'from':refs}))

    def renewal(self):
        plan=mission.overview(self.h)['renewals']['check']
        return dict(plan,objective='test for a residual anomaly',reason='initial value superseded',cost='1 check')

    def test_first_issue_after_second_measurement_only_one_changed(self):
        self.give('A',8)
        self.give('B',3)
        self.follow(['A','B'])
        self.h.put('left',0)
        self.give('A',0)
        plan=self.renewal()
        self.assertEqual([c['task'] for c in plan['changed']],['A'])
        before=self.h.snapshot()
        broken=deepcopy(plan)
        broken['inputs'].pop()
        for bad in [None,broken,dict(plan,claim='C2'),dict(plan,reason=' '),dict(plan,changed=[])]:
            with self.assertRaises(ValueError):
                mission.issue(self.h,'check',renew=bad)
        self.assertEqual(before,self.h.snapshot())
        t=self.give('check',0,renew=plan)
        self.assertEqual(t['objective'],plan['objective'])
        self.assertEqual(t['decision']['evidence'],t['inputs'])
        self.assertEqual(t['decision']['rationale'],plan['reason'])
        self.assertEqual(self.h.snapshot()['tasks']['check']['objective'],'explain delta=8')
        self.assertEqual(self.h.verify(),[])
        state=self.h.snapshot()
        x=next(e['detail'] for e in state['events'] if e['kind']=='decision')
        x['changed'][0]['current_sha256']='0'*64
        with self.assertRaisesRegex(ValueError,'renewal references'):
            replay(state)
        package=self.root/'updated.zip'
        bundle.export(self.base,package)
        bundle.audit(package)

    def test_request_stale_between_list_and_issue(self):
        self.give('A',8)
        self.follow(['A'])
        self.h.put('left',5)
        self.give('A',5)
        plan=self.renewal()
        self.h.put('left',0)
        self.give('A',0)
        with self.assertRaisesRegex(ValueError,'review latest'):
            mission.issue(self.h,'check',renew=plan)
        self.assertEqual(self.give('check',0,renew=self.renewal())['inputs'][0]['version'],3)

    def test_failure_can_change_cause_or_be_resolved(self):
        self.give('A',8,'failed')
        self.follow(['A'],inspect_failed=['A'],only_on_failure=['A'])
        self.h.retry('A','measure again')
        self.give('A',11,'failed')
        with self.assertRaisesRegex(ValueError,'cited evidence replaced'):
            mission.issue(self.h,'check')
        self.give('check',11,renew=self.renewal())
        self.h.retry('A','corrected')
        self.give('A',0)
        state=mission.overview(self.h)
        self.assertEqual(state['tasks']['check'],'skipped')
        self.assertEqual(state['renewals'],{})
        self.assertEqual(state['errors'],[])

    def test_no_revision_does_not_allow_changing_the_goal(self):
        self.give('A',8)
        self.follow(['A'])
        with self.assertRaisesRegex(ValueError,'without a changed'):
            mission.issue(self.h,'check',renew=dict(objective='other question'))
        self.assertEqual(self.give('check',8)['objective'],'explain delta=8')


if __name__=='__main__':
    unittest.main()
