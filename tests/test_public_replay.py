"""Public-only checks use temporary contracts, real computations and small manifests."""
from copy import deepcopy
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory
import unittest

from src import adaptive_check, catalog, offline, replay_inputs, series, study
from src.dispatch import digest, read, write
from src.edition import STUDY_ID, REPORT, REPORT_DIR


ROOT = Path(__file__).resolve().parents[1]


class PublicReplay(unittest.TestCase):
    def setUp(self):
        self.root = Path(self.enterContext(TemporaryDirectory()))

    def test_one_changed_reference_preserves_solver_and_failed_record(self):
        case = read(ROOT/'inputs/C1.json')
        changed = deepcopy(case)
        self.assertEqual(case['rows'][0]['target'][1], 1.980129)
        changed['rows'][0]['target'][1] = 1.980139
        with study.create_spectrum(self.root, case) as first:
            self.assertEqual(study.work_ready(first)['compare'], 'done')
            original = first.result('solve')['values']
        with study.create_spectrum(self.root, changed) as trial:
            state = study.work_ready(trial)
            self.assertEqual(state, dict(limits='done', solve='done', compare='failed'))
            self.assertEqual(trial.result('solve')['values'], original)
            comparison = trial.result('compare')
            self.assertEqual(comparison['status'], 'failed')
            self.assertEqual(sum(item['ok'] for item in comparison['values']), 8)
            anomaly, = comparison['anomalies']
            self.assertEqual((anomaly['delta'], anomaly['mode'], anomaly['decision']), (.4, 2, 'below'))
            self.assertGreater(anomaly['error'], changed['atol'])
            self.assertIn('核对来源、转录、版本、单位和观测量', comparison['next'])
            self.assertNotIn('另查数值截断', comparison['next'])
            finding = comparison['assessment']
            self.assertEqual(finding['execution'], 'completed')
            self.assertEqual(finding['comparison'], 'different')
            self.assertEqual(finding['cause'], 'undetermined')
            self.assertEqual(finding['facts']['different'], 1)
            self.assertFalse(trial.verify())
            # A separate truncation check remains possible. It does not identify
            # the source of a disagreement or change the original receipt.
            scan = series.scan(dict(rows=changed['rows'][:1], atol=changed['atol']))[1]
            self.assertEqual(scan['matched_degrees'], [])
            self.assertEqual(scan['unresolved'], [])
            self.assertEqual(trial.result('compare'), comparison)

    def test_replay_profile_guards_numerical_inputs(self):
        for name in replay_inputs.MANIFESTS:
            path = Path('inputs/replay')/(name+'.json')
            profile = read(ROOT/path)
            with self.subTest(name=name):
                data = replay_inputs.load(ROOT, name, profile['protocol'])
                self.assertEqual(set(data), set(profile['sources']))
        name = 'origin'
        path = Path('inputs/replay/origin.json')
        profile = read(ROOT/path)
        for key in [path, *profile['sources']]:
            (self.root/key).parent.mkdir(exist_ok=True, parents=True)
            shutil.copyfile(ROOT/key, self.root/key)
        protocol = profile['protocol']
        with (self.root/protocol).open('ab') as stream:
            stream.write(b' ')
        with self.assertRaisesRegex(ValueError, 'changed study input'):
            replay_inputs.load(self.root, name, protocol)
        profile['sources'][protocol] = digest(self.root/protocol)
        (self.root/path).unlink()
        write(self.root/path, profile)
        with self.assertRaisesRegex(ValueError, 'manifest changed'):
            replay_inputs.load(self.root, name, protocol)

    def test_reference_table_covers_every_physical_rank(self):
        from src import adaptive
        models, _ = adaptive.parameters()
        expected = {(m['table'], m['group'], k, m['variant']) for m in models.values()
                    for k in range(1, m['modes']+1)}
        refs = adaptive_check.reference(lambda path: (ROOT/path).read_bytes())
        self.assertEqual(len(models), 158)
        self.assertEqual(len(expected), 562)
        # The sensitivity table also has a reused "both" entry wherever
        # finite support substitution leaves a model unchanged.
        from src.degree import models as all_models
        from src.penalty import substitute
        identical = {(m['table'], m['group'], k, 'both')
                     for m in all_models(which=('primary',))
                     if substitute(m, 'both')['params'] == m['params']
                     for k in range(1, m['modes']+1)}
        self.assertEqual(len(identical), 68)
        self.assertTrue(expected.isdisjoint(identical))
        self.assertEqual(set(refs) - identical, expected)
        for t, g, k, variant in identical:
            self.assertEqual(refs[t, g, k, variant], refs[t, g, k, 'primary'])
        self.assertTrue(all(0 < a <= b for a, b in refs.values()))

    def test_edition_links_and_public_claim_digests(self):
        folder = self.root/REPORT_DIR
        folder.mkdir(parents=True)
        page = folder/'index.html'
        page.write_text('<section id="results"><a href="REPORT.md">Report</a></section>', encoding='utf8')
        (self.root/'README.md').write_text(f'[report]({REPORT})', encoding='utf8')
        report = self.root/REPORT
        report.write_text('[table](index.html#results)', encoding='utf8')
        example = dict(key='sample', title='example', status='fixture', domain='workflow',
                       scope='test', location='example', interpretation='fixture', limits='fixture',
                       chain={key: [REPORT] for key in catalog.ROLES})
        write(self.root/catalog.INDEX, dict(schema=1, study_id=STUDY_ID, claims=[example],
                                          files={REPORT: digest(report)}))
        result = offline.inspect(self.root)
        self.assertEqual(result['errors'], [])
        self.assertEqual((result['claims'], result['verified_files']), (1, 1))
        report.write_text('[table](index.html#missing)', encoding='utf8')
        errors = offline.inspect(self.root)['errors']
        self.assertTrue(any('missing anchor' in e for e in errors))
        self.assertTrue(any('unmatched evidence' in e for e in errors))
        page.write_text('<script src="https://example.org/example.js"></script>', encoding='utf8')
        self.assertTrue(any('active content' in e for e in offline.inspect(self.root)['errors']))


if __name__ == '__main__':
    unittest.main()
