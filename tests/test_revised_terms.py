"""Draft citations and custom acceptance instructions must move together."""
import unittest
from src import mission
if __package__:
    from .test_renewal import Renewal as _Base
else:
    from test_renewal import Renewal as _Base


class RevisedTerms(unittest.TestCase):
    setUp=_Base.setUp
    give=_Base.give
    follow=_Base.follow
    renewal=_Base.renewal

    def test_proposal_written_before_revision(self):
        self.give('A',8)
        stale=mission.overview(self.h)['receipts']
        self.h.put('left',0)
        self.give('A',0)
        draft=dict(self.context,reason='original reason',evidence='A was high',cost='one check',
                   tasks=[dict(id='check',objective='explain eight',depends=['A'])])
        draft['from']=['A']
        before=self.h.snapshot()
        with self.assertRaisesRegex(ValueError,'multiple receipts'):
            mission.add(self.h,draft)
        with self.assertRaisesRegex(ValueError,'outdated receipt'):
            mission.add(self.h,dict(draft,expected=stale))
        self.assertEqual(before,self.h.snapshot())
        draft.update(expected=mission.overview(self.h)['receipts'],reason='delta now zero',evidence='A updated')
        draft['tasks'][0]['objective']='confirm updated reading'
        mission.add(self.h,draft)
        self.assertEqual(self.give('check',0)['objective'],'confirm updated reading')
        self.assertEqual(self.h.verify(),[])

    def test_replacement_of_custom_accept_stop(self):
        self.give('A',8)
        self.follow(['A'],accept='explain eight',stop='stop on zero')
        self.h.put('left',0)
        self.give('A',0)
        form=self.renewal()
        self.assertEqual(form['previous_terms'],dict(accept='explain eight',stop='stop on zero'))
        with self.assertRaisesRegex(ValueError,'custom acceptance'):
            mission.issue(self.h,'check',renew=form)
        form.update(accept='measure current value',stop='stop if data missing')
        ticket=self.give('check',0,renew=form)
        self.assertEqual(ticket['accept'],form['accept']+' '+mission.FORMAT)
        self.assertEqual(ticket['stop'],form['stop'])
        self.assertFalse(ticket['delegation'])
        self.assertEqual(self.h.verify(),[])

    def test_second_change_uses_last_terms_and_rejects_old_authorization(self):
        self.give('A',8)
        self.follow(['A'],accept='first',stop='original stop')
        self.h.put('left',0)
        self.give('A',0)
        first=dict(self.renewal(),accept='second',stop='current stop')
        ticket=self.give('check',0,status='failed',renew=first)
        self.h.retry('check','worker could not complete')
        again=self.renewal()
        self.assertEqual(again['previous_terms'],dict(accept='second',stop='current stop'))
        self.assertEqual(again['previous_review']['instance'],ticket['instance'])
        self.assertEqual(again['previous_objective'],first['objective'])
        self.assertEqual(again['next_attempt'],2)
        self.assertEqual(again['changed'],[])
        with self.assertRaisesRegex(ValueError,'review latest inputs'):
            mission.issue(self.h,'check',renew=first)
        self.h.put('left',2)
        self.give('A',2)
        second=self.renewal()
        delta,=second['changed']
        self.assertEqual((delta['prior_attempt'],delta['current_attempt']),(2,3))
        self.assertEqual(second['previous_terms'],again['previous_terms'])
        self.give('check',2,renew=dict(second,accept='third',stop='third stop'))
        self.assertEqual(self.h.verify(),[])

    def test_explicit_return_to_default_must_not_revive_first_conditions(self):
        self.give('A',8)
        self.follow(['A'],uses=['right'],accept='only eight',stop='stop at zero')
        self.h.put('left',0)
        self.give('A',0)
        first=dict(self.renewal(),accept=mission.ACCEPT,stop=mission.STOP)
        ticket=self.give('check',0,renew=first)
        self.assertEqual(ticket['decision']['renewal_version'],3)
        self.h.put('right',4)
        second=self.renewal()
        self.assertEqual(second['previous_terms'],dict(accept=mission.ACCEPT,stop=mission.STOP))
        self.assertEqual(second['changed'],[])
        with self.assertRaisesRegex(ValueError,'custom acceptance'):
            mission.issue(self.h,'check',renew=second)
        new=self.give('check',0,renew=dict(second,accept=mission.ACCEPT,stop=mission.STOP))
        self.assertEqual(new['stop'],mission.STOP)
        self.assertTrue(new['accept'].startswith(mission.ACCEPT))
        self.assertNotIn('only eight',new['accept'])
        self.assertEqual(self.h.verify(),[])


del _Base
if __name__=='__main__':
    unittest.main()
