"""Check that the public Batch F numbers and verdict follow from the published measurements."""
import json
import statistics
import unittest
from decimal import Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / 'examples/batch_f_aggregate.json').read_text(encoding='utf-8'))
README = (ROOT / 'README.md').read_text(encoding='utf-8')
CLAIMS = (ROOT / 'docs/CLAIMS.md').read_text(encoding='utf-8')


def median(build, metric):
    return statistics.median(DATA['speed_tokens_per_s'][build][metric])


class BatchFAggregateTests(unittest.TestCase):
    def test_verdict_follows_from_the_rule(self):
        ratio = median('rebuild', 'pp512') / median('stock', 'pp512')
        limits = DATA['rule']['kld_limits']
        inside = {build: all(Decimal(DATA['kld'][build][key]) <= Decimal(limit) for key, limit in limits.items())
                  for build in ('stock', 'rebuild')}
        self.assertGreaterEqual(ratio, float(DATA['rule']['min_prompt_speed_ratio']))
        self.assertEqual(inside, {'stock': True, 'rebuild': False})
        self.assertEqual(DATA['verdict'], 'NOT_ADOPTED')
        self.assertIn('**Outcome: NOT ADOPTED.**', README)
        self.assertIn('| The rebuild replaces the official build | NOT_ADOPTED |', CLAIMS)

    def test_speed_text(self):
        stock = median('stock', 'pp512')
        rebuild = median('rebuild', 'pp512')
        self.assertIn(f'| {stock:.1f} tokens/s | {rebuild:.1f} tokens/s | at least 1.10× | {rebuild / stock:.2f}×, pass |', README)
        self.assertIn(f'from {stock:.1f} to {rebuild:.1f} tokens/s', README)
        self.assertIn(f"| {median('stock', 'tg128'):.2f} tokens/s | {median('rebuild', 'tg128'):.2f} tokens/s |", README)
        speeds = DATA['speed_tokens_per_s']
        ratios = [new / old for old, new in zip(speeds['stock']['pp512'], speeds['rebuild']['pp512'])]
        self.assertEqual(len(ratios), DATA['scope']['pairs'])
        self.assertIn(f'between {min(ratios):.3f}× and {max(ratios):.3f}×', README)

    def test_kld_text(self):
        old, new = DATA['kld']['stock'], DATA['kld']['rebuild']
        for key in ('mean_kld_nats', 'p999_kld_nats'):
            self.assertIn(f"| {old[key]} | {new[key]} | at most {DATA['rule']['kld_limits'][key]} | Fail |", README)
        flips = [f"{float(value['top1_flip_rate']) * 100:.3f}%" for value in (old, new)]
        self.assertIn(f'| {flips[0]} | {flips[1]} | at most {flips[0]} | Fail |', README)
        self.assertIn(f"moved by {new['median_kld_nats']} nats and the largest by {new['maximum_kld_nats']}", README)

    def test_predictions_were_wrong(self):
        low, high = map(float, DATA['predictions']['speed_change_pct'])
        change = 100 * (median('rebuild', 'pp512') / median('stock', 'pp512') - 1)
        self.assertGreater(change, high)
        self.assertIn(f'by −{-low:.0f}% to +{high:.0f}% and rose by {change:.0f}%', README)
        for key, (_, top) in DATA['predictions']['rebuild_kld'].items():
            self.assertGreater(Decimal(DATA['kld']['rebuild'][key]), Decimal(top))


if __name__ == '__main__':
    unittest.main()
