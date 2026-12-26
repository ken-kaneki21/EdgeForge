"""Check that the public Batch G numbers and verdict follow from the published per-question results."""
import json
import math
import random
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / 'examples/batch_g_aggregate.json').read_text(encoding='utf-8'))
README = (ROOT / 'README.md').read_text(encoding='utf-8')
CLAIMS = (ROOT / 'docs/CLAIMS.md').read_text(encoding='utf-8')
LIMITS = ('30', '90')


def signed(value, digits=1):
    return f'{value:+.{digits}f}'.replace('-', '\u2212')


def differences(setup, first, second, limits=LIMITS):
    hits = setup['correct_in_time']
    return [sum(int(hits[first][t][n]) - int(hits[second][t][n]) for t in limits) / len(limits)
            for n in range(DATA['scope']['questions'])]


def percentile(ordered, percent):
    position = (len(ordered) - 1) * percent / 100
    low = math.floor(position)
    return ordered[low] + (ordered[math.ceil(position)] - ordered[low]) * (position - low)


def effect(values):
    settings = DATA['bootstrap']
    rng = random.Random(settings['seed'])
    means = sorted(sum(rng.choices(values, k=len(values))) / len(values) for _ in range(settings['resamples']))
    tail = (100 - settings['interval_percent']) / 2
    return {'points': 100 * sum(values) / len(values),
            'interval': [100 * percentile(means, tail), 100 * percentile(means, 100 - tail)]}


class BatchGAggregateTests(unittest.TestCase):
    def test_effects_and_verdict_follow_from_the_answers(self):
        passed = []
        for name, setup in DATA['setups'].items():
            for key, other in (('derived_minus_fixed', 'fixed'), ('derived_minus_none', 'none')):
                found, published = effect(differences(setup, 'derived', other)), setup[key]
                self.assertAlmostEqual(found['points'], published['points'], places=6)
                for got, want in zip(found['interval'], published['interval']):
                    self.assertAlmostEqual(got, want, delta=0.051)
                low, high = published['interval']
                self.assertIn(f"{signed(published['points'])} ({signed(low)} to {signed(high)})", README)
            main = setup['derived_minus_fixed']
            if name in DATA['rule']['slower_setups'] and main['points'] >= DATA['rule']['min_points'] and main['interval'][0] > 0:
                passed.append(name)
        self.assertGreaterEqual(len(passed), DATA['rule']['min_slower_setups'])
        self.assertEqual(DATA['verdict'], 'SUPPORTED')
        self.assertIn(f'**Outcome: SUPPORTED, on {len(passed)} of 3 slower setups.**', README)
        self.assertIn('| The derived budget beats no thinking | NOT_SUPPORTED |', CLAIMS)

    def test_counts_table(self):
        for name, setup in DATA['setups'].items():
            hits = setup['correct_in_time']
            count = {(arm, t): hits[arm][t].count('1') for arm in hits for t in LIMITS}
            self.assertTrue(all(len(hits[arm][t]) == DATA['scope']['questions'] for arm in hits for t in LIMITS))
            row = (f"| {count['fixed', '30']} | {count['derived', '30']} | {count['fixed', '90']} | "
                   f"{count['derived', '90']} ({setup['derived_budget']['90']} tokens) | {count['none', '90']} |")
            line = next(text for text in README.splitlines() if text.startswith(f'| {name}') and 'threads' in text)
            self.assertTrue(line.endswith(row), line)

    def test_where_the_gain_came_from(self):
        for setup in DATA['setups'].values():
            self.assertEqual(setup['derived_budget']['30'], 0)
            self.assertEqual(setup['correct_in_time']['derived']['30'], setup['correct_in_time']['none']['30'])
            self.assertLess(setup['derived_minus_none']['points'], 0)
        at_30 = effect(differences(DATA['setups']['R0'], 'derived', 'fixed', ['30']))
        self.assertIn(f"gained {at_30['points']:.0f} points at 30 s", README)
        clear = [name for name, setup in DATA['setups'].items()
                 if effect(differences(setup, 'derived', 'fixed', ['90']))['interval'][0] > 0]
        self.assertEqual(clear, ['R3'])

    def test_speed_drift_text(self):
        drift = {name: 100 * (setup['speed_tokens_per_s']['scored_median'] / setup['speed_tokens_per_s']['calibration_p10'] - 1)
                 for name, setup in DATA['setups'].items()}
        self.assertIn(f"{-drift['R1']:.1f}% below the calibrated speed on R1 and {-drift['R3']:.1f}% below on R3", README)


if __name__ == '__main__':
    unittest.main()
