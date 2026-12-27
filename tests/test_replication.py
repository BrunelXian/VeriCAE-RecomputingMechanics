"""Stop at a genuine work boundary and check that a resume trusts only project inputs."""
import contextlib
import io
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import unittest
from src import extended
from src.dispatch import read,digest
from src.hatchery import Hatchery
from src.reproduce import stable, ROOT


class Reproduction(unittest.TestCase):
    def setUp(self):
        (ROOT/'tmp').mkdir(exist_ok=True)
        tmp=TemporaryDirectory(dir=ROOT/'tmp')
        self.addCleanup(tmp.cleanup)
        self.base=Path(tmp.name)

    def test_stop_before_first_claim_and_after_real_claim(self):
        with extended.setup(self.base,'part') as h:
            base=h.base
            with patch.object(extended.time,'perf_counter',side_effect=[0,5]):
                outcome=extended.run(h,1)
            self.assertEqual(outcome,dict(processed=0,remaining=len(h.snapshot()['tasks'])))
        with Hatchery(base) as h:
            # Run one real model, clock is controlled only in the runner.
            import time
            from types import SimpleNamespace
            clock=iter([0,0,5])
            with patch.object(extended,'time',SimpleNamespace(perf_counter=lambda: next(clock))):
                res=extended.run(h,1)
            self.assertEqual(res,dict(processed=1,remaining=outcome['remaining']-1))
            self.assertFalse(h.verify())
            self.assertEqual(len(h.snapshot()['attempts']),1)
            self.assertFalse((base/'summary.json').exists())
            self.assertFalse((base/'comparison.csv').exists())

    def test_stable_only_excludes_wall_measure_at_top(self):
        d=dict(cpu=2,cpu_s=3,solution=dict(cpu=4,interval=['a','b']))
        self.assertEqual(stable(d),stable(dict(solution=d['solution'])))
        self.assertNotEqual(stable(d),stable(dict(solution=dict(interval=['a','b']))))
        self.assertNotEqual(stable(d),stable(dict(d,miss=True)))
