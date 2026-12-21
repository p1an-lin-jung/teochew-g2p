"""潮拼合法性检查的测试。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pypengim import PyPengIm, validity  # noqa: E402


class TestValid(unittest.TestCase):
    def test_valid_syllables(self):
        for s in ('zui2', 'ba1', 'a1', 'ng5', 'm7', 'hm2', 'hng6', 'ngh4', 'ngh8', 'nin5', 'muênh8',
                  'big8', 'big4', 'kiêh4', 'ziu0', 'nga1', 'ê1', 'giuh4', 'huainh4', 'bhuêng7'):
            self.assertTrue(validity.is_valid(s), s)

    def test_zero_initial(self):
        self.assertEqual(validity.parse('uêng1'), ('', 'uêng', '1', False))
        self.assertEqual(validity.parse('ng5'), ('', 'ng', '5', True))

    def test_x_becomes_s(self):
        self.assertEqual(validity.normalize(' Xua1 '), 'sua1')
        self.assertTrue(validity.is_valid('xua1'))
        self.assertTrue(validity.is_valid('XUÊNG1'.lower()))

    def test_neutral_tone(self):
        for s in ('ziu0', 'big0', 'ng0'):
            self.assertTrue(validity.is_valid(s), s)


class TestInvalid(unittest.TestCase):
    def assertReason(self, text, keyword):
        ok, reason = validity.check(text)
        self.assertFalse(ok, text)
        self.assertIn(keyword, reason)

    def test_tones(self):
        self.assertReason('ziu4', '非入声')
        self.assertReason('ziu8', '非入声')
        self.assertReason('nin4', '非入声')
        self.assertReason('big1', '入声')
        self.assertReason('zab2', '入声')
        self.assertReason('zah3', '入声')
        self.assertReason('zui9', '0–8')
        self.assertReason('zui', '缺少声调')

    def test_initial(self):
        for ch in 'fjqvyw':
            self.assertReason(ch + 'a1', '声母')
        self.assertReason('fuh4', '声母')

    def test_final(self):
        self.assertReason('zzz1', '韵母')
        self.assertReason('kae1', '韵母')

    def test_lookup_rejects_invalid(self):
        tool = PyPengIm()
        self.assertEqual(tool.lookup('ziu4')['segments'], [])
        self.assertEqual(tool.lookup('fuh4')['segments'], [])
        self.assertEqual(tool.lookup('xuan')['segments'][0], ['suan'])


if __name__ == '__main__':
    unittest.main()
