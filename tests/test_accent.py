"""口音互转的测试。

运行：在仓库根目录执行 ``python -m unittest discover -s tests -v``。只依赖标准库和 PyYAML。
"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pypengim.accent import AccentConverter  # noqa: E402

CONVERTER = AccentConverter()
CODES = list(CONVERTER.accents())


class TestRegistry(unittest.TestCase):
    def test_accents(self):
        self.assertEqual(CONVERTER.accents()['tc'], '府城')
        for code in ('hs', 'bh', 'ky', 'st', 'th', 'gz_c', 'gz_g', 'ap'):
            self.assertIn(code, CONVERTER.accents())

    def test_unknown_accent(self):
        with self.assertRaises(ValueError):
            CONVERTER.convert_char('冤', 'uang6', 'xx', 'tc')
        with self.assertRaises(ValueError):
            CONVERTER.convert_char('冤', 'uang6', 'st', 'xx')


class TestKnownValues(unittest.TestCase):
    def test_from_teochew_city(self):
        self.assertEqual(CONVERTER.convert_char('冤', 'uêng1', 'tc', 'st'), ['uang1'])

    def test_to_teochew_city(self):
        self.assertEqual(CONVERTER.convert_char('冤', 'uang1', 'st', 'tc'), ['uêng1'])

    def test_between_two_non_city_accents(self):
        """汕头 -> 揭阳，结果必须等于直接从府城转揭阳。"""
        for tc in CONVERTER._vocab()['冤']:
            st = CONVERTER.convert_char('冤', tc, 'tc', 'st')[0]
            self.assertEqual(CONVERTER.convert_char('冤', st, 'st', 'ky'), CONVERTER.convert_char('冤', tc, 'tc', 'ky'))

    def test_same_accent_is_identity(self):
        self.assertEqual(CONVERTER.convert_char('悬', 'hiang5', 'st', 'st'), ['hiang5'])

    def test_polyphone_merged_readings(self):
        """汕头 hiang5 是“悬”三个府城读音合并后的结果，还原时要都保留。"""
        self.assertEqual(set(CONVERTER.to_base('悬', 'hiang5', 'st')), {'hiêng5', 'huin5', 'nguin5'})

    def test_unknown_char_or_reading_does_not_fail(self):
        self.assertEqual(CONVERTER.convert_char('𠀀', 'ba1', 'st', 'ky'), ['ba1'])
        self.assertEqual(CONVERTER.convert_char('悬', 'zzz9', 'st', 'ky'), ['zzz9'])

    def test_convert_word(self):
        self.assertEqual(CONVERTER.convert_word('冤家', [['uang1'], ['gê1']], 'st', 'tc'), [['uêng1'], ['gê1']])
        # 非汉字原样
        self.assertEqual(CONVERTER.convert_word('悬A', [['hiang5'], ['A']], 'st', 'ky'), [['hiang5'], ['A']])



class TestWordLevel(unittest.TestCase):
    """词级映射：只有整个词出现、府城读音对得上时才生效（揭阳「家己」ga1 di7|li7）。"""

    def test_word_rule_from_base(self):
        self.assertEqual(CONVERTER.convert_from_base('家己', [['ga1'], ['gi7']], 'ky'), [['ga1'], ['di7', 'li7']])
        # 在更长的词里也生效
        self.assertEqual(CONVERTER.convert_from_base('家己人', [['ga1'], ['gi7'], ['nang5']], 'ky'),
                         [['ga1'], ['di7', 'li7'], ['nang5']])

    def test_word_rule_not_applied_elsewhere(self):
        # 单字、读音对不上、其它口音，都不受影响
        self.assertEqual(CONVERTER.convert_from_base('己', [['gi7']], 'ky'), [['gi7']])
        self.assertEqual(CONVERTER.convert_from_base('家己', [['gê1'], ['gi2']], 'ky'), [['gê1'], ['gi2']])
        self.assertEqual(CONVERTER.convert_from_base('家己', [['ga1'], ['gi7']], 'st'), [['ga1'], ['gi7']])

    def test_word_rule_between_accents(self):
        self.assertEqual(CONVERTER.convert_word('家己', [['ga1'], ['di7']], 'ky', 'tc'), [['ga1'], ['gi7']])
        self.assertEqual(CONVERTER.convert_word('家己', [['ga1'], ['li7']], 'ky', 'st'), [['ga1'], ['gi7']])
        self.assertEqual(CONVERTER.convert_word('家己', [['ga1'], ['gi7']], 'st', 'ky'), [['ga1'], ['di7', 'li7']])

    def test_char_rules_still_work_inside_words(self):
        self.assertEqual(CONVERTER.convert_from_base('冤家', [['uêng1'], ['gê1']], 'st'), [['uang1'], ['gê1']])


class TestRules(unittest.TestCase):
    """总体规则 + 条件规则 + 特例表（优先级：词级 > 字级 > 条件规则 > 总体规则）。"""

    def test_final_rules(self):
        self.assertEqual(CONVERTER.apply_rules('ging1', 'ky'), 'gêng1')      # 揭阳 ing -> êng
        self.assertEqual(CONVERTER.apply_rules('diam1', 'th'), 'diang1')     # 澄海无闭口韵
        self.assertEqual(CONVERTER.apply_rules('diam1', 'st'), 'diam1')      # 汕头保留闭口韵
        self.assertEqual(CONVERTER.apply_rules('hng1', 'st'), 'heng1')       # 成音节鼻音整体替换

    def test_modern_husiann_and_banghong(self):
        # 现代府城：元音高化
        self.assertEqual(CONVERTER.apply_rules('diam1', 'hs'), 'diem1')
        self.assertEqual(CONVERTER.apply_rules('diab4', 'hs'), 'dieb4')
        self.assertEqual(CONVERTER.apply_rules('diou5', 'hs'), 'dieu5')
        self.assertEqual(CONVERTER.apply_rules('dam1', 'hs'), 'dam1')
        # 枫凤：没有闭口韵
        self.assertEqual(CONVERTER.apply_rules('diam1', 'bh'), 'diêng1')
        self.assertEqual(CONVERTER.apply_rules('diab4', 'bh'), 'diêg4')
        self.assertEqual(CONVERTER.apply_rules('diou5', 'bh'), 'diou5')
        # 互转
        self.assertEqual(CONVERTER.convert_char('甜', 'diêng5', 'bh', 'hs'), ['diem5'])
        self.assertEqual(CONVERTER.convert_char('甜', 'diêng5', 'bh', 'tc'), ['diam5'])

    def test_conditional_rules(self):
        self.assertEqual(CONVERTER.apply_rules('big8', 'ky'), 'biag8')       # b 声母 8 调 ig -> iag
        self.assertEqual(CONVERTER.apply_rules('big4', 'ky'), 'bêg4')        # 其它声调走总体规则
        self.assertEqual(CONVERTER.apply_rules('mong2', 'ky'), 'moun2')      # m 声母 ong -> oun
        self.assertEqual(CONVERTER.apply_rules('dong1', 'ky'), 'dong1')
        self.assertEqual(CONVERTER.apply_rules('boi2', 'gz_g'), 'buê2')      # 金石唇音 oi -> uê
        self.assertEqual(CONVERTER.apply_rules('goi2', 'gz_g'), 'goi2')

    def test_exception_overrides_rule(self):
        self.assertEqual(CONVERTER.apply_rules('bing1', 'ky'), 'bêng1')
        self.assertEqual(CONVERTER.convert_char('宾', 'bing1', 'tc', 'ky'), ['biang1'])   # 字级特例
        self.assertEqual(CONVERTER.convert_char('品', 'bing2', 'tc', 'ky'), ['bêng2', 'pêng2'])  # 特例：规则只给 bêng2

    def test_rule_applies_to_chars_not_in_table(self):
        self.assertEqual(CONVERTER.convert_char('𠀀', 'ging1', 'tc', 'ky'), ['gêng1'])

    def test_illegal_syllable_untouched(self):
        self.assertEqual(CONVERTER.apply_rules('A', 'ky'), 'A')
        self.assertEqual(CONVERTER.convert_from_base('A', [['None']], 'ky'), [['None']])


class TestRoundTrip(unittest.TestCase):
    """词典里全部 (字, 府城音) 转到任意口音再还原，必须能回到原来的府城音节。"""

    def test_every_accent_round_trip(self):
        for code in CODES:
            lost = []
            for ch, prons in CONVERTER._vocab().items():
                for tc in prons:
                    for target in CONVERTER._to_accent(ch, tc, code):
                        if tc not in CONVERTER.to_base(ch, target, code):
                            lost.append((ch, tc, target))
            self.assertEqual(lost, [], (code, lost[:5]))

    def test_cross_accent_consistent_with_city_route(self):
        """任意两个口音互转，结果必须包含直接由府城转目标口音的结果。"""
        for a in CODES:
            for b in CODES:
                for ch, prons in list(CONVERTER._vocab().items())[::15]:   # 抽样 1/15，保证速度
                    for tc in prons:
                        expected = set(CONVERTER._to_accent(ch, tc, b))
                        for source in CONVERTER._to_accent(ch, tc, a):
                            got = set(CONVERTER.convert_char(ch, source, a, b))
                            self.assertTrue(expected <= got, (a, b, ch, tc, source, expected, got))


class TestSyllableOnly(unittest.TestCase):
    """只有音节、不知道汉字时，是粗略转换，只检查接口行为。"""

    def test_candidates_sorted_and_known(self):
        cands = CONVERTER.candidates('hiang5', 'st')
        self.assertIn('hiêng5', cands)
        self.assertEqual(CONVERTER.candidates('zzz9', 'st'), [])
        self.assertEqual(CONVERTER.candidates('ba1', 'tc'), ['ba1'])

    def test_convert_syllable_never_empty(self):
        self.assertTrue(CONVERTER.convert_syllable('hiang5', 'st', 'ky'))
        self.assertEqual(CONVERTER.convert_syllable('zzz9', 'st', 'ky'), ['zzz9'])


if __name__ == '__main__':
    unittest.main()