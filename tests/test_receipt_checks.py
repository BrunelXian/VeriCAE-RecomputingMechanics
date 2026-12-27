"""Mandatory numerical checks survive direct intake and are visible in the event audit."""
from contextlib import contextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from src import adaptive as a,ledger,origin,receipt_checks as rules
from src.hatchery import Hatchery
from src.dispatch import read
from src.study import record,response,step


@contextmanager
def fresh(module=a):
    root=a.ROOT/'tmp'
    root.mkdir(exist_ok=True)
    with TemporaryDirectory(dir=root) as folder:
        with Hatchery(module.setup('acceptance',Path(folder))) as h:
            yield h


def stage(h,name,change=None,source=None):
    t=h.claim(name,executor='operator')
    data=a.solve(*a.assignment(t['kind'],list(h.resolve(t).values())))
    if change:
        change(data)
    gap=bool(data['missing'])
    result=response(data,'controlled measurement','Ω，无量纲',failed=gap)
    with patch.object(h,'submit',return_value=None):
        record(h,t,result,['unittest'],int(gap),source=a.source() if source is None else source)
    return t


class NumericalReceipts(unittest.TestCase):
    def test_without_callback_even_a_single_wrong_coefficient_digest_is_denied(self):
        with fresh() as h:
            def swap(data):
                row=data['records'][0]
                data['records'][0]=[row[0],'0'*64,*row[2:]]
            t=stage(h,'q1g01_primary',swap)
            before=h.snapshot()
            for hook in (None,lambda *args:None):
                with self.assertRaisesRegex(ValueError,'assigned adaptive solution'):
                    h.submit(t['task'],t['instance'],validate=hook)
                self.assertEqual(before,h.snapshot())
            self.assertIsNone(h._load_attempt(t['task'])['artifact'])

    def test_frozen_cohort_checks_two_files_before_queue_creation(self):
        from src.dispatch import write,digest
        (a.ROOT/'tmp').mkdir(exist_ok=True)
        with TemporaryDirectory(dir=a.ROOT/'tmp') as folder:
            root=Path(folder)
            cfg=read(a.ROOT/a.PLAN)
            models=read(a.ROOT/a.band.MODELS)
            models['models']['orders01/q1g01_primary']['params']['bodyR'][0]=0.9
            write(root/a.band.MODELS,models)
            cfg['sources'][a.band.MODELS]=digest(root/a.band.MODELS)
            write(root/a.PLAN,cfg)
            with patch.object(a,'ROOT',root),self.assertRaisesRegex(ValueError,'frozen protocol'):
                a.setup('case')
            self.assertFalse((root/'runs').exists())
            def mixed(key):
                return ((root if key==a.band.MODELS else a.ROOT)/key).read_bytes()
            with self.assertRaisesRegex(ValueError,'physical model'):
                a.fixed_inputs(mixed)

    def test_reported_comparison_and_exit_are_coupled(self):
        from src.adaptive_check import disposition,reference
        for values,result in [({'compatible':2},('compatible',0)),
                              ({'compatible':1,'unresolved':1},('unresolved',3)),
                              ({'unresolved':1,'different':1},('different',1))]:
            self.assertEqual(disposition(dict(ranks=2,comparison=values)),result)
        for value in ({},{'compatible':1},{'compatible':1,'other':1},{'different':True,'compatible':1}):
            with self.assertRaisesRegex(ValueError,'incomplete comparison'):
                disposition(dict(ranks=2,comparison=value))
        with self.assertRaisesRegex(ValueError,'reference calculation file'):
            reference(lambda p:b'table,group,mode')

    def test_authoritative_source_and_rule(self):
        with fresh() as h:
            t=stage(h,'q1g01_primary',source={})
            with self.assertRaisesRegex(ValueError,'registered numerical source'):
                h.submit(t['task'],t['instance'])
            def mutate(ticket,delivery,files):
                ticket.pop('receipt_check')
            with self.assertRaisesRegex(ValueError,'changed ticket'):
                h.submit(t['task'],t['instance'],validate=mutate)
            self.assertFalse(h.verify())

    def test_valid_failure_is_signed_and_creates_a_guarded_followup(self):
        with fresh() as h:
            t=stage(h,'q6g05_primary')
            self.assertEqual(t['receipt_check'],rules.ADAPTIVE)
            receipt=h.submit(t['task'],t['instance'])
            self.assertEqual(read(h.base/receipt)['receipt_check'],rules.ADAPTIVE)
            self.assertEqual(a.schedule(h),1)
            state=h.snapshot()
            self.assertEqual(state['tasks']['right_q6g05_primary']['receipt_check'],rules.ADAPTIVE)
            self.assertEqual(state['status'][t['task']],'failed')
            self.assertFalse(h.verify())
            def altered(path):
                data=read(h.base/path)
                if path==receipt or path==t['ticket_path']:
                    data.pop('receipt_check')
                return data
            with self.assertRaisesRegex(ValueError,'numerical receipt rule'):
                ledger.replay(state,altered)
            def unstamped(path):
                data=read(h.base/path)
                if path==receipt:
                    data.pop('receipt_check')
                return data
            with self.assertRaisesRegex(ValueError,'numerical check'):
                ledger.replay(state,unstamped)

    def test_reserved_correction_name_needs_an_actual_correction(self):
        with fresh(origin) as h:
            extra=step('reverse_compare_a_117',origin.SPEC,'incorrect role',['params_a','rule','degree_117'])
            extra['receipt_check']=rules.ORIGIN
            h.plan([extra],'wrong kind')
            before=h.snapshot()
            with self.assertRaisesRegex(ValueError,'incorrect origin task or cause'):
                origin.run(h,'all')
            self.assertEqual(before,h.snapshot())
            with self.assertRaisesRegex(ValueError,'reverse_compare_a_117'):
                origin.outcome(before,'all')

    def test_checked_cohort_does_not_silently_relax_controls(self):
        with fresh(origin) as h:
            h.put('degree_117',119)
            with self.assertRaisesRegex(ValueError,'protocol or degree'):
                origin.run(h,'initial')
            self.assertFalse(h.snapshot()['attempts'])

    def test_archived_study_is_readable_but_not_a_new_assignment(self):
        # Model the old route schema explicitly, without importing a private database.
        with fresh(origin) as h:
            state=h.snapshot()
        parent='compare_b_117'
        new='reverse_'+parent
        job=step(new,origin.NEW,'legacy fixture',depends=[parent],failed=[parent])
        job.update(only_on_failure=[parent],observed_field='diagnosis')
        state['tasks'][new]=job
        for spec in state['tasks'].values():
            spec.pop('receipt_check',None)
        origin.verify_routes(state)
        with self.assertRaisesRegex(ValueError,'audit legacy'):
            origin.verify_routes(state,current=True)
        state['tasks']['reverse_compare_b_117']['depends']=['compare_c_117']
        with self.assertRaisesRegex(ValueError,'incorrect origin task'):
            origin.verify_routes(state)

    def test_unregistered_rule_cannot_be_named_by_a_job(self):
        with fresh(origin) as h:
            self.assertEqual({j['receipt_check'] for j in h.snapshot()['tasks'].values()},{rules.ORIGIN})
            spec=step('extra',origin.CERT,'test',['params_a','rule'])
            spec['receipt_check']='custom'
            with self.assertRaisesRegex(ValueError,'unknown receipt rule'):
                h.plan([spec],'invalid rule')
            self.assertNotIn('extra',h.snapshot()['tasks'])


if __name__=='__main__':
    unittest.main()
