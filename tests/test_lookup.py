"""拼音反查的测试。需要 jieba 以外的依赖：无（只用词典和口音配置）。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pypengim.accent import AccentConverter  # noqa: E402
from pypengim.lexicon import LexiconStore  # noqa: E402
from pypengim.lookup import ACCENT, EXACT, FUZZY, PinyinLookup, normalize_input, parse_query_syllable  # noqa: E402

LEX = LexiconStore()
LOOKUP = PinyinLookup(LEX, AccentConverter(LEX))


def texts(cands):
    return [c.text for c in cands]


class TestInput(unittest.TestCase):
    def test_ee_means_e_hat(self):
        self.assertEqual(normalize_input('DieeZiu'), 'diêziu')

    def test_parse(self):
        self.assertIsNotNone(parse_query_syllable('ziu'))
        self.assertTrue(parse_query_syllable('ziu1')[1])
        self.assertFalse(parse_query_syllable('ziu')[1])
        self.assertEqual(LOOKUP.search_chars('xyz'), [])


class TestChars(unittest.TestCase):
    def test_tone_optional(self):
        self.assertIn('州', texts(LOOKUP.search_chars('ziu')))
        self.assertIn('州', texts(LOOKUP.search_chars('ziu1')))
        self.assertNotIn('州', texts(LOOKUP.search_chars('ziu2')))

    def test_nasal_styles_equivalent(self):
        self.assertEqual(set(texts(LOOKUP.search_chars('ni5'))), set(texts(LOOKUP.search_chars('nin5'))))

    def test_accent_fuzzy(self):
        # 「京」等府城 -ing 字，揭阳读 -êng；「羊」府城 iên5，揭阳/汕头 ion5
        cands = {c.text: c for c in LOOKUP.search_chars('ion5')}
        self.assertIn('羊', cands)
        self.assertEqual(cands['羊'].match, ACCENT)
        self.assertEqual(cands['羊'].pinyin, 'iên5')
        self.assertNotIn('羊', texts(LOOKUP.search_chars('ion5', accent_fuzzy=False)))

    def test_coda_fuzzy(self):
        cands = {c.text: c for c in LOOKUP.search_chars('diang1')}
        self.assertIn('沾', cands)                     # 沾 diam1：-m/-ng 模糊（澄海等口音本来也读 diang1）
        self.assertIn(cands['沾'].match, (ACCENT, FUZZY))
        self.assertNotIn('沾', texts(LOOKUP.search_chars('diang1', fuzzy_coda=False, accent_fuzzy=False)))

    def test_exact_first(self):
        cands = LOOKUP.search_chars('gêng1')
        self.assertEqual(cands[0].match, EXACT)
        self.assertEqual(sorted(c.score for c in cands), [c.score for c in cands])


class TestWordsAndSegments(unittest.TestCase):
    def test_segment(self):
        self.assertEqual(LOOKUP.segment('suantao')[0], ['suan', 'tao'])
        self.assertEqual(LOOKUP.segment("diê5'ziu1")[0], ['diê5', 'ziu1'])
        self.assertEqual(LOOKUP.segment('xyz'), [])

    def test_words(self):
        self.assertEqual(texts(LOOKUP.search('suantao')['words'])[0], '汕头')
        self.assertIn('潮州', texts(LOOKUP.search('dieeziu')['words']))
        self.assertIn('潮州', texts(LOOKUP.search('diê5 ziu1')['words']))
        jieyang = {c.text: c for c in LOOKUP.search('geegion')['words']}     # 揭阳话：gêg ion
        self.assertIn('揭阳', jieyang)
        self.assertEqual(jieyang['揭阳'].pinyin, 'gig4 iên5')

    def test_search_shape(self):
        r = LOOKUP.search('ziu')
        self.assertEqual(r['segments'][0], ['ziu'])
        self.assertEqual([s for s, _ in r['chars']], ['ziu'])
        self.assertIn('只有', texts(r['words']))          # 其它切法 zi u 的词也会列出
        self.assertEqual(LOOKUP.search('   '), {'segments': [], 'words': [], 'chars': []})


if __name__ == '__main__':
    unittest.main()
