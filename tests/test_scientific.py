"""Public arithmetic controls. No commercial programs or stored solver fields."""
from fractions import Fraction as F
import unittest

from src.scientific import assess, quadrature_check, spectral_assessment


class ScientificDecision(unittest.TestCase):
    def compare(self, **changes):
        options = dict(observable="tip displacement", unit="mm", reference="10",
                       prediction="10.1", tolerance="0.01", scale="relative",
                       source="synthetic readings", provenance="verified")
        return assess(**(options | changes))

    def test_closed_boundary_and_box(self):
        point = self.compare()
        self.assertEqual(point['comparison'], 'compatible')
        self.assertEqual(point['facts']['absolute_error'], '1/100')
        joint = self.compare(prediction_relative='0.001', reference_half_width='0.005',
                             display_places=2)
        self.assertEqual((joint['nominal'], joint['comparison']), ('compatible', 'uncertain'))
        self.assertEqual(joint['support'], 'insufficient')
        self.assertEqual(joint['protocol']['denominator'], 'reference')
        self.assertEqual(joint['protocol']['unit'], 'mm')
        self.assertEqual(joint['protocol']['display_places'], 2)
        self.assertEqual(self.compare(prediction="10.1000000000000000001")['comparison'], 'different')
        self.assertEqual(self.compare(prediction="11", reference_half_width=".2")['comparison'], 'different')

    def test_overlap_negative_and_zero(self):
        overlap = self.compare(reference="-10", prediction="-10.1", prediction_relative=".02")
        self.assertEqual(overlap['facts']['absolute_error_interval'][0], '0')
        self.assertEqual(overlap['comparison'], 'uncertain')
        self.assertEqual(self.compare(reference='0')['comparison'], 'undefined')
        self.assertEqual(self.compare(reference_half_width='10')['comparison'], 'undefined')
        self.assertEqual(self.compare(scale="absolute", reference=0, prediction=0,
                                      tolerance=0)['comparison'], 'compatible')

    def test_execution_and_identity_are_independent_of_compatibility(self):
        report = self.compare(provenance='unknown')
        self.assertEqual(report['execution'], 'completed')
        self.assertEqual(report['delivery'], 'unknown')
        self.assertEqual(report['comparison'], 'unassessed')
        self.assertEqual(self.compare(provenance='rejected')['support'], 'insufficient')
        self.assertEqual(self.compare(execution='failed')['comparison'], 'unassessed')
        self.assertEqual(self.compare(reference=None)['comparison'], 'missing')
        self.assertEqual(self.compare(stability='unstable')['support'], 'insufficient')

    def test_cases_cannot_be_promoted_by_fit(self):
        for label, scope in [('same_table', 'same_table_only'), ('holdout', 'holdout_only'),
                             ('observation', 'observed_only'),
                             ('continuous_bound', 'point_with_supplied_bound_only')]:
            result = self.compare(evidence=label, prediction="10")
            self.assertEqual(result['support'], scope)
            self.assertEqual(result['cause'], 'undetermined')
            self.assertEqual(result['stability'], 'unknown')

    def test_closer_to_print_can_be_farther_from_continuous_reference(self):
        coarse = self.compare(prediction='10.01')
        fine = self.compare(prediction='10.35')
        self.assertEqual((coarse['comparison'], fine['comparison']), ('compatible', 'different'))
        a, b = (self.compare(reference='10.36', prediction=x, evidence='holdout')
                for x in ['10.01', '10.35'])
        self.assertEqual((a['comparison'], b['comparison']), ('different', 'compatible'))
        self.assertEqual(b['cause'], 'undetermined')

    def test_quadrature_aliasing_holds_even_a_print_match(self):
        # On [-1,1] the midpoint misses x². Simpson integrates this polynomial exactly.
        f = lambda x: x*x
        low = 2*f(0)
        high = F(f(-1)+4*f(0)+f(1), 3)
        q = dict(low=low, high=high, unit="1", absolute_tolerance="0.001")
        result = self.compare(quadrature=q, stability='stable')
        self.assertEqual(result['nominal'], 'compatible')
        self.assertEqual(result['quadrature']['difference'], '2/3')
        self.assertEqual(result['stability'], 'unstable')
        self.assertEqual(result['support'], 'insufficient')
        # Both rules agree on a constant. Agreement alone gives no convergence proof.
        ok = self.compare(quadrature=q | dict(low=2, high=2))
        self.assertEqual(ok['quadrature']['status'], 'consistent')
        self.assertEqual(ok['stability'], 'unknown')
        self.assertEqual(quadrature_check(**(q | dict(absolute_tolerance=high)))['status'],
                         'consistent')

    def test_non_numbers_and_ambiguous_settings_fail(self):
        for options in [dict(prediction='inf'), dict(reference='nan'), dict(tolerance=True),
                        dict(reference_half_width=-.1), dict(prediction_relative=-1),
                        dict(scale='percent'), dict(unit=''), dict(observable=None),
                        dict(tolerance='1/0'), dict(provenance='claimed'),
                        dict(stability='probably'), dict(display_places=True),
                        dict(assumptions='linear'), dict(evidence='proof-by-fit')]:
            with self.subTest(options=options), self.assertRaises(ValueError):
                self.compare(**options)

    def test_mixed_print_verdicts_keep_both_investigations(self):
        protocol = dict(atol=1, rtol=0)
        rows = [dict(ok=v, reference=10, certificate=dict(certified=True, lo=a, hi=b))
                for v, a, b in [(True, 9, 11), (False, 12, 13), (None, 11, 12)]]
        result = spectral_assessment(rows, protocol)
        self.assertEqual(result['comparison'], 'different')
        self.assertEqual(result['facts'], dict(total=3, compatible=1, different=1, uncertain=1))
        self.assertIn('转录', result['next'])
        self.assertIn('夹界', result['next'])
        uncertain = spectral_assessment(rows[2:], protocol)
        self.assertEqual(uncertain['comparison'], 'uncertain')
        self.assertEqual(uncertain['support'], 'insufficient')
        with self.assertRaises(ValueError):
            spectral_assessment([], protocol)
        with self.assertRaises(ValueError):
            spectral_assessment([dict(ok=True)], protocol)
        with self.assertRaises(ValueError):
            spectral_assessment([rows[0] | dict(ok=False)], protocol)
