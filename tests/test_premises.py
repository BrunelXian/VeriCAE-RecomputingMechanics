"""Direct supplies and uncited dependencies also affect an investigation."""
import unittest
from src import mission,renewal
from src.ledger import replay
if __package__:
    from .test_renewal import Renewal as _Base
else:
    from test_renewal import Renewal as _Base


class Premises(unittest.TestCase):
    setUp=_Base.setUp
    give=_Base.give
    follow=_Base.follow
    renewal=_Base.renewal

    def draft(self,*,extra=False):
        d=dict(self.context,reason='reading above threshold',cost='one check',evidence='8 observed',
               tasks=[dict(id='check',objective='explain alarm above 5',uses=['limit'],
                           depends=['A','B'] if extra else ['A'])])
        d['from']=['A']
        return d

    def test_first_issue_cannot_reuse_threshold(self):
        self.h.put('limit',5)
        self.give('A',8)
        mission.add(self.h,self.draft())
        self.h.put('limit',10)
        before=self.h.snapshot()
        plan=self.renewal()
        change,=plan['input_changes']
        self.assertEqual((change['name'],change['prior_version'],change['current_version']),('limit',1,2))
        self.assertEqual(plan['changed'],[])
        for obj in [None,dict(plan,input_changes=[])]:
            with self.assertRaises(ValueError):
                mission.issue(self.h,'check',renew=obj)
        self.assertEqual(before,self.h.snapshot())
        t=self.give('check',0,renew=dict(plan,objective='is the alarm still warranted?'))
        self.assertEqual(t['inputs'][0]['version'],2)
        self.h.put('limit',5)
        later=self.renewal()
        self.assertEqual(later['input_changes'][0]['prior_version'],2)
        self.assertEqual(later['input_changes'][0]['current_version'],3)
        self.assertEqual(self.h.verify(),[])

    def test_draft_revision_and_false_baseline(self):
        self.h.put('limit',5)
        self.give('A',8)
        draft=self.draft()
        old=mission.overview(self.h)['inputs']['limit']
        self.h.put('limit',10)
        with self.assertRaisesRegex(ValueError,'direct input revised'):
            mission.add(self.h,draft)
        with self.assertRaisesRegex(ValueError,'outdated expected_inputs'):
            mission.add(self.h,dict(draft,expected_inputs=dict(limit=old)))
        curr=mission.overview(self.h)['inputs']['limit']
        mission.add(self.h,dict(draft,expected_inputs=dict(limit=curr)))
        snapshot=self.h.snapshot()
        self.assertEqual(mission.overview(self.h)['renewals'],{})
        plan=next(e['detail'] for e in snapshot['events'] if e['kind']=='plan' and e['detail']['before'])
        plan['evidence']['bound']['check']['direct']['limit']=old
        with self.assertRaisesRegex(ValueError,'input binding'):
            replay(snapshot)

    def test_extra_pending_then_replaced(self):
        self.h.put('limit',5)
        self.give('A',8)
        mission.add(self.h,dict(self.draft(extra=True),expected_other=dict(B=None)))
        self.give('B',3)
        first=self.renewal()
        self.assertIsNone(first['input_changes'][0]['prior_attempt'])
        with self.assertRaisesRegex(ValueError,'other input changed'):
            mission.issue(self.h,'check')
        self.give('check',0,renew=first)
        self.h.put('right',6)
        self.give('B',6)
        with self.assertRaisesRegex(ValueError,'other input changed'):
            mission.issue(self.h,'check')
        plan=self.renewal()
        change,=plan['input_changes']
        self.assertEqual((change['task'],change['prior_attempt'],change['current_attempt']),('B',1,2))
        self.give('check',0,renew=plan)
        self.assertEqual(self.h.verify(),[])

    def test_first_receipt_racing_with_a_draft(self):
        self.h.put('limit',5)
        self.give('A',8)
        draft=self.draft(extra=True)
        draft['expected']=mission.overview(self.h)['receipts']
        self.h.put('right',10)
        self.give('B',10)
        with self.assertRaisesRegex(ValueError,'other dependency requires'):
            mission.add(self.h,draft)
        with self.assertRaisesRegex(ValueError,'outdated expected_other'):
            mission.add(self.h,dict(draft,expected_other=dict(B=None)))
        self.assertNotIn('check',self.h.snapshot()['tasks'])

    def test_extra_with_replaced_result_requires_binding(self):
        self.h.put('limit',5)
        self.give('A',8)
        self.give('B',3)
        draft=self.draft(extra=True)
        stale=mission.overview(self.h)['receipts']['B']
        self.h.put('right',6)
        self.give('B',6)
        with self.assertRaisesRegex(ValueError,'other dependency requires'):
            mission.add(self.h,draft)
        with self.assertRaisesRegex(ValueError,'outdated expected_other'):
            mission.add(self.h,dict(draft,expected_other=dict(B=stale)))
        current=mission.overview(self.h)['receipts']['B']
        mission.add(self.h,dict(draft,expected_other=dict(B=current)))
        self.h.put('right',9)
        self.give('B',9)
        self.assertEqual(self.renewal()['input_changes'][0]['prior_attempt'],2)
        self.assertEqual(self.h.verify(),[])

    def test_old_plan_readable_and_pending_legacy_issue_is_protected(self):
        self.h.put('limit',5)
        self.give('A',8)
        mission.add(self.h,self.draft())
        self.h.put('limit',10)
        snapshot=self.h.snapshot()
        plan=next(e['detail'] for e in snapshot['events'] if e['kind']=='plan' and e['detail']['before'])
        plan['evidence'].pop('bound')
        plan['evidence'].pop('checked')
        replay(snapshot)
        self.assertEqual(renewal.proposals(snapshot)['check']['input_changes'][0]['prior_version'],1)


del _Base
if __name__=='__main__':
    unittest.main()
