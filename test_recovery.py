import unittest
import numpy as np
from recovery import Observation, decode, rectify, search_views

VOCAB = list('Aب۲3')


def sample(frame='a'):
    return Observation('t', frame, 'demo', np.eye(4)*9, np.ones(4), np.eye(4))


class Tests(unittest.TestCase):
    def test_views(self):
        img = np.full((60, 150, 3), 40, np.uint8)
        original, bright = search_views(img)
        self.assertGreater(bright.mean(), original.mean())
        corners = [[10, 10], [123, 12], [130, 53], [5, 45]]
        raw, enhanced, inv = rectify(img, corners, (128, 48))
        self.assertEqual(raw.shape, enhanced.shape)
        np.testing.assert_allclose(inv[:2, 2]/inv[2, 2], [10, 10])
        with self.assertRaises(ValueError):
            rectify(img, corners[::-1], (128, 48))

    def test_complementary(self):
        a, b = sample(), sample('b')
        a.visible[1] = b.visible[2] = 0
        self.assertEqual(decode([a], VOCAB)['text'], 'A?۲3')
        self.assertEqual(decode([a,b], VOCAB)['text'], 'Aب۲3')

    def test_hallucination_conflict_and_hidden(self):
        a, b = sample(), sample('b')
        a.glyphs[0] = b.glyphs[0] = 0
        b.glyphs[2] = [1,0,0,0]
        a.logits[1] = b.logits[1] = 0
        self.assertEqual(decode([a,b], VOCAB)['text'], '???3')
        a.visible[:] = 0
        self.assertEqual(decode([a], VOCAB)['status'], 'unreadable')

    def test_reject_mixed_evidence(self):
        a, b = sample(), sample('b')
        with self.assertRaises(ValueError):
            decode([a,a], VOCAB)
        b.track = 'other'
        with self.assertRaises(ValueError):
            decode([a,b], VOCAB)
