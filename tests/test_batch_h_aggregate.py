"""Check that the public Batch H numbers and verdict follow from the published per-question results."""
import json
import math
import random
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DATA = json.loads((ROOT / 'examples/batch_h_aggregate.json').read_text(encoding='utf-8'))
README = (ROOT / 'README.md').read_text(encoding='utf-8')
CLAIMS = (ROOT / 'docs/CLAIMS.md').read_text(encoding='utf-8')
GSM, ARC = DATA['answers']['gsm8k'], DATA['answers']['arc']
UNREADABLE = (-math.inf,)


def policy(name):
    """Return one (correct, seconds) pair per question."""
    cases = []
    for data in (GSM, ARC):
        for n, seconds in enumerate(data['quick_seconds']):
            correct, again = int(data['quick_correct'][n]), False
            if name == 'always':
                correct, seconds = int(data['think_correct'][n]), data['think_seconds'][n]
            elif name == 'perfect':
                again = not correct
            elif name == 'token' or (name in ('dart', 'both') and data is ARC):
                again = data['quick_readable'][n] == '0'
            elif name in ('dart', 'both'):
                correct, seconds = int(data['draft1_correct'][n]), data['pair_seconds'][n]
                again = data['drafts'][n] == 'u'
            if again:
                correct, seconds = int(data['think_correct'][n]), seconds + data['think_seconds'][n]
            cases.append((correct, seconds))
    return cases


def rate(cases):
    return 60 * sum(correct for correct, _ in cases) / sum(seconds for _, seconds in cases)


def scored(name, data):
    """Return one (score, correct) pair per question."""
    if name == 'token' or data is ARC:
        return [(UNREADABLE if value is None else (value,), right == '1')
                for value, right in zip(data['quick_answer_logprob'], data['quick_correct'])]
    rows = []
    for state, value, right in zip(data['drafts'], data['draft1_answer_logprob'], data['draft1_correct']):
        score = UNREADABLE if state == 'u' else (int(state),) if name == 'dart' else (int(state), value)
        rows.append((score, right == '1'))
    return rows


def auroc(name, readable_only=False):
    wins = pairs = 0
    for data in (GSM, ARC):
        rows = [row for row in scored(name, data) if not readable_only or row[0] != UNREADABLE]
        right = [score for score, correct in rows if correct]
        wrong = [score for score, correct in rows if not correct]
        wins += sum((a > b) + (a == b) / 2 for a in right for b in wrong)
        pairs += len(right) * len(wrong)
    return wins / pairs


def percentile(ordered, percent):
    position = (len(ordered) - 1) * percent / 100
    low = math.floor(position)
    return ordered[low] + (ordered[math.ceil(position)] - ordered[low]) * (position - low)


class BatchHAggregateTests(unittest.TestCase):
    def test_policy_table_and_verdict(self):
        labels = {'never': 'Never think', 'perfect': 'Perfect check (not possible in practice)', 'always': 'Always think',
                  'token': 'Check: token probability of the final answer', 'dart': 'Check: two drafts must agree', 'both': 'Check: both'}
        for name, label in labels.items():
            cases, published = policy(name), DATA['policies'][name]
            self.assertEqual(len(cases), 200)
            self.assertEqual(sum(correct for correct, _ in cases), published['correct'])
            self.assertAlmostEqual(rate(cases), published['per_minute'], places=5)
            minutes = sum(seconds for _, seconds in cases) / 60
            self.assertIn(f"| {label} | {published['correct']:.0f} | {minutes:.1f} | {rate(cases):.2f} |", README)
        self.assertLessEqual(rate(policy('perfect')), rate(policy('never')))
        self.assertEqual(DATA['verdict'], 'NOT SUPPORTED')
        self.assertIn('**Outcome: NOT SUPPORTED, stopped on the development questions.**', README)
        self.assertIn('gives more correct answers per minute than never thinking | NOT_SUPPORTED |', CLAIMS)

    def test_why_thinking_again_loses(self):
        never, perfect = policy('never'), policy('perfect')
        wrong = [n for n, (correct, _) in enumerate(never) if not correct]
        fixed = sum(perfect[n][0] for n in wrong)
        extra = sum(perfect[n][1] - never[n][1] for n in wrong) / len(wrong)
        all_fixed = 60 * len(never) / sum(seconds for _, seconds in perfect)
        self.assertIn(f'took {extra:.0f} s on average and fixed {fixed} of the {len(wrong)} wrong answers', README)
        self.assertIn(f'fixed all {len(wrong)}, the rate would have been {all_fixed:.2f}', README)
        self.assertLess(all_fixed, rate(never))

    def test_interval_for_the_perfect_check(self):
        settings = DATA['bootstrap']
        rng = random.Random(settings['seed'])
        never, perfect = policy('never'), policy('perfect')
        groups = [list(range(100)), list(range(100, 200))]
        found = []
        for _ in range(settings['resamples']):
            chosen = [n for group in groups for n in rng.choices(group, k=len(group))]
            found.append(rate([perfect[n] for n in chosen]) - rate([never[n] for n in chosen]))
        found.sort()
        low, high = percentile(found, 2.5), percentile(found, 97.5)
        for got, want in zip((low, high), DATA['perfect_minus_never_interval']):
            self.assertAlmostEqual(got, want, places=6)
        gap = rate(never) - rate(perfect)
        self.assertIn(f'was {gap:.2f} correct answers per minute below never thinking (95% CI {-high:.2f} to {-low:.2f} below)', README)

    def test_auroc_table(self):
        for name, label in (('token', 'Token probability'), ('dart', 'Two drafts'), ('both', 'Both')):
            published = DATA['auroc'][name]
            self.assertAlmostEqual(auroc(name), published['pooled'], places=9)
            self.assertGreaterEqual(published['pooled'], DATA['rule']['min_auroc'])
            low, high = published['interval']
            row = f'| {label} | {auroc(name):.3f} ({low:.3f}\u2013{high:.3f}) | {auroc(name, readable_only=True):.3f} |'
            self.assertIn(row, README)

    def test_repeatability_text(self):
        changed = sum(a != b for a, b in zip(GSM['quick_correct'], GSM['draft1_correct']))
        same = DATA['repeatability']['draft1_text_same_as_quick']
        self.assertIn(f'on {same} of 100 GSM8K questions, and {changed} of 100 changed between right and wrong', README)


if __name__ == '__main__':
    unittest.main()
