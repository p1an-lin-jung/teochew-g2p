"""注音流程各组件（规范化、分词、读音预测、结果对象）与门面类的测试。

运行：在仓库根目录执行 ``python -m pytest tests`` 或 ``python -m unittest discover -s tests``。
需要 jieba、wetext。
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pypengim import PyPengIm, pyPengIm  # noqa: E402
from pypengim.lexicon import LexiconStore  # noqa: E402
from pypengim.normalizer import TextNormalizer  # noqa: E402
from pypengim.predictor import HeteronymPredictor, RulePredictor  # noqa: E402
from pypengim.result import G2PResult, WordToken  # noqa: E402
from pypengim.syllable import Syllable  # noqa: E402

TOOL = PyPengIm()


class TestSyllable(unittest.TestCase):
    def test_parse(self):
        s = Syllable.parse('zui2')
        self.assertEqual((s.initial, s.final, s.tone, s.syllabic_nasal, s.low_freq), ('z', 'ui', '2', False, False))
        self.assertEqual(Syllable.parse('bhuêng7').initial, 'bh')
        self.assertTrue(Syllable.parse('ng5').syllabic_nasal)
        self.assertTrue(Syllable.parse('gia1*').low_freq)
        self.assertEqual(str(Syllable.parse('gia1*')), 'gia1*')
        self.assertEqual(Syllable.parse('gia1*').plain, 'gia1')
        for bad in ('None', '，', 'A', 'zui', ''):
            self.assertIsNone(Syllable.parse(bad), bad)

    def test_properties(self):
        self.assertTrue(Syllable.parse('zab8').is_checked)
        self.assertFalse(Syllable.parse('zam1').is_checked)
        self.assertEqual(Syllable.parse('diê5').toneless, 'diê')
        self.assertEqual(str(Syllable.parse('ni5').nasalized()), 'nin5')
        self.assertEqual(str(Syllable.parse('nin5').denasalized()), 'ni5')


class TestNormalizer(unittest.TestCase):
    def test_numbers(self):
        n = TextNormalizer()
        self.assertEqual(n.normalize('价格是12.5元'), '价格是十二点五元')
        self.assertEqual(n.normalize('2026年12月20日'), '二零二六年十二月二十日')
        self.assertEqual(n.normalize('涨了15%'), '涨了百分之十五')

    def test_keeps_markers_and_spaces(self):
        n = TextNormalizer()
        self.assertEqual(n.normalize(' 我 要 3 个# '), ' 我 要 三 个# ')
        self.assertEqual(n.normalize('生理# 倚赖#'), '生理# 倚赖#')
        self.assertEqual(n.normalize(''), '')


class TestPredictors(unittest.TestCase):
    def setUp(self):
        self.lexicon = LexiconStore()

    def test_rule_dict_priority(self):
        rule = RulePredictor(self.lexicon)
        self.assertEqual(rule.predict(['生理'])[0].readings, [['sên1'], ['li2']])      # 普通话词义
        self.assertEqual(rule.predict(['生理#'])[0].readings, [['sêng1'], ['li2']])    # 潮汕话词义
        self.assertEqual(rule.predict(['*'])[0].readings, [['None']])
        self.assertEqual(rule.predict(['', ' ']), [])

    def test_heteronym(self):
        tokens = HeteronymPredictor(self.lexicon).predict_text('家')
        self.assertIn('gê1', tokens[0].readings[0])
        self.assertTrue(any(py.endswith('*') for py in tokens[0].readings[0]))


class TestResult(unittest.TestCase):
    def test_pinyin_seq_and_pairs(self):
        result = G2PResult([WordToken('潮州', [['diê5'], ['ziu1']]), WordToken('，', [['None']]),
                            WordToken('家', [['gê1', 'ga1*']])])
        self.assertEqual(result.pinyin_seq(), 'diê5 ziu1 ， gê1|ga1')
        self.assertEqual(result.pairs(), [('潮', 'diê5'), ('州', 'ziu1'), ('，', None), ('家', 'gê1|ga1')])
        self.assertEqual(result.to_dict('pujn')['pinyin_seq'], 'tie5 tsiu1 ， ke1|ka1')
        self.assertEqual(result.to_dict()['result'][0], ['潮州', ['diê5'], ['ziu1']])

    def test_unknown_char_inside_manual_word(self):
        # 手动分词时标点没有用空格隔开：序列里只输出该标点，不输出整个词
        result = TOOL.convert('粿条，爱', auto_split=False)
        self.assertEqual(result.pinyin_seq(), 'guê2 diou5 ， ain3')
        self.assertEqual(TOOL.pinyin('粿条，爱', auto_split=False)['pinyin_seq'], 'guê2 diou5 ， ain3')


class TestFacade(unittest.TestCase):
    def test_legacy_alias_and_attrs(self):
        self.assertIs(pyPengIm, PyPengIm)
        self.assertIs(TOOL.vocab, TOOL.lexicon['char_main'])
        self.assertIs(TOOL.word_dict, TOOL.lexicon['word_common'])
        with self.assertRaises(AttributeError):
            TOOL.no_such_attr

    def test_pinyin_format(self):
        out = TOOL.pinyin('中心 企业')
        self.assertEqual(out['result'], [['中心', ['dong1'], ['sim1']], ['企业', ['gi6'], ['ngiab8']]])
        self.assertEqual(out['pinyin_seq'], 'dong1 sim1 gi6 ngiab8')
        self.assertEqual(TOOL.pinyin('方耀 翁万达')['surname_notice'], [['方', ['bung1']], ['翁', ['êng1']]])

    def test_normalize_switch(self):
        self.assertNotIn('2', TOOL.pinyin('2026年')['pinyin_seq'])
        self.assertTrue(TOOL.pinyin('2026年', normalize=False)['pinyin_seq'].startswith('2 0 2 6'))
        self.assertTrue(PyPengIm(normalize=False).pinyin('3个')['pinyin_seq'].startswith('3'))

    def test_convert_returns_result(self):
        result = TOOL.convert('潮州', accent='st')
        self.assertIsInstance(result, G2PResult)
        self.assertEqual(result.pairs(), [('潮', 'dio5'), ('州', 'ziu1')])

    def test_errors(self):
        with self.assertRaises(ValueError):
            TOOL.pinyin('潮州', scheme='nope')
        with self.assertRaises(ValueError):
            TOOL.pinyin('潮州', mode='nope')

    def test_does_not_touch_global_jieba(self):
        import jieba
        TOOL.pinyin('我去潮州食粿条')
        self.assertFalse(jieba.dt.initialized)

    def test_ipa_and_phoneme_tolerate_non_syllables(self):
        self.assertEqual(TOOL.to_phoneme('zui2 ， ng5'), ['z ui2', '，', 'ng5'])
        self.assertEqual(TOOL.to_IPA('zui2|ng5 ，')[1], '，')
        self.assertEqual(TOOL.to_phoneme(''), [''])


if __name__ == '__main__':
    unittest.main()
