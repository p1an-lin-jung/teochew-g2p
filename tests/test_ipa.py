"""国际音标 -> 潮拼 反向转换的测试。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pypengim import PyPengIm  # noqa: E402
from pypengim.ipa import ipa_to_pengim  # noqa: E402

TOOL = PyPengIm()


class TestReverse(unittest.TestCase):
    def test_known_values(self):
        cases = {
            'ts ui ˥˧': 'zui2', 'tsui˥˧': 'zui2', 'tʰ iep ˥': 'tieb8', 'ŋ ˥': 'ng5',
            'hŋ ˧˥': 'hng6', 'ŋʔ ˥': 'ngh8', 'hŋʔ ˨': 'hngh4', 'hm ˥˧': 'hm2',
            'm ˩': 'm7', 'ui ˥˧': 'ui2', 'b ueŋ ˩': 'bhuêng7', 't ie ˥': 'diê5',
            's ũã ˧': 'suan1', 'ts ap ˥': 'zab8',
        }
        for ipa, expected in cases.items():
            self.assertEqual(ipa_to_pengim(ipa), expected, ipa)

    def test_invalid(self):
        for text in ('xyz', '', 'tsui', 'ts ui ˥˧˥', 'ʰ ˥'):
            self.assertIsNone(ipa_to_pengim(text), text)

    def test_round_trip_all_lexicon_syllables(self):
        from test_romanization import KNOWN_BAD, load_lexicon_syllables
        for s in load_lexicon_syllables():
            if s in KNOWN_BAD:      # 词典里的笔误（fuh4 用了声母 f、ghueh8 非入声却是 8 调），不在音标表里
                continue
            self.assertEqual(TOOL.from_IPA(TOOL.to_IPA(s)[0]), s, s)
            self.assertEqual(TOOL.from_IPA(TOOL.to_IPA(s, blank=False)[0]), s, s)

    def test_facade_sequence(self):
        seq = TOOL.to_IPA('zui2 zab8')   # 列表，每项一个音节
        self.assertEqual(seq, ['ts ui ˥˧', 'ts ap ˥'])
        self.assertEqual(TOOL.from_IPA(seq), ['zui2', 'zab8'])
        self.assertEqual(TOOL.from_IPA(['ts ui ˥˧', 'bad']), ['zui2', None])
        self.assertEqual(TOOL.from_IPA('ts ui ˥˧|ts ap ˥'), 'zui2|zab8')


if __name__ == '__main__':
    unittest.main()
