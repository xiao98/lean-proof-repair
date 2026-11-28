"""Protect the semantic-axis mapping in the six-permutation follow-up."""
import itertools
import unittest

from analyze_followup import permutation_choices


class OptionAssignments(unittest.TestCase):
    def test_strong_letter_bias_cancels_but_semantic_preference_remains(self):
        rows = []
        for perm in itertools.permutations(('root', 'branch', 'last')):
            mapping = dict(zip('ABC', perm))
            # The greedy answer is A in every layout; the latent preference is for last.
            weights = {k: b * (2 if a == 'last' else 1)
                       for k, b, a in zip('ABC', [100, 4, 1], perm)}
            norm = sum(weights.values())
            rows.append({'cohort':'test', 'theorem':'T', 'kind':'demo', 'detailed':0,
                         'label_to_action':mapping, 'probabilities':{k:v/norm for k,v in weights.items()}})
        decisions, _ = permutation_choices(rows)
        self.assertEqual(list(decisions.values()), ['last'])
        with self.assertRaisesRegex(ValueError, 'Missing permutation'):
            permutation_choices(rows[:-1])


if __name__ == '__main__':
    unittest.main()
