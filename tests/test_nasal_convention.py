"""约定检查：声母为 m / n / ng 时，元音一律带鼻化（韵母末尾加 -n，喉塞音 h 之前加 -n，即 -nh）。

例如 ni5 写作 nin5，mê2 写作 mên2，muêh8 写作 muênh8。以辅音收尾的韵母（-ng -m -b -g -d）、
已经带鼻化的韵母，以及成音节鼻音（m ng hm hng hngh ngh）不受影响。

这条约定让数据更适合声学模型建模：鼻音声母后的元音本来就是鼻化的，写出来才能和 IPA 的 ã、ẽ 对上。
运行：python -m unittest discover -s tests -v
"""
import glob
import os
import re
import sys
import unicodedata
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

SKIP = ('mandarin_to_teochew', 'jieba_userdict', 'homophone_substitution')
SYLLABLE = re.compile(r'^(ng|m|n)([a-zê]+)([1-8])$')
PURE_NASALS = {'m', 'ng', 'hm', 'hng', 'hngh', 'ngh'}
CODA = ('ng', 'nd', 'm', 'b', 'g', 'd')


def needs_nasalization(token):
    """鼻音声母 + 以元音或 h 收尾（还没带 n）的音节，应该写成带鼻化的形式。"""
    m = SYLLABLE.match(token)
    if not m:
        return False
    initial, final, _ = m.groups()
    if initial + final in PURE_NASALS:
        return False
    if final.endswith(('nh', 'n')) or final.endswith(CODA):
        return False
    return final[-1] in 'aeiouêh'


def tokens_of(path):
    """词典里每条记录的读音 token；口音表还要把键里的府城读音也算进来。"""
    with open(path, encoding='utf-8') as fr:
        for number, line in enumerate(fr, 1):
            line = line.rstrip('\r\n')
            if '#' not in line or line.startswith('%'):
                continue
            key, value = line.split('#', 1)
            found = re.split(r'[|\s]+', value)
            if 'accent_convert' in path and '_' in key:
                found += key.split('_', 1)[1].split()      # 词级映射的键含多个府城音节
            for token in found:
                token = token.rstrip('*')
                if re.fullmatch(r'[a-zê]+[1-8]', token):
                    yield number, line, token


def data_files():
    files = glob.glob(os.path.join(ROOT, 'pypengim', 'data', 'char_dict', '*.txt'))
    files += glob.glob(os.path.join(ROOT, 'pypengim', 'data', 'word_dict', '*.txt'))
    files += glob.glob(os.path.join(ROOT, 'pypengim', 'data', 'accent_convert', 'to_*.txt'))
    return sorted(f for f in files if not any(s in f for s in SKIP))


class TestRule(unittest.TestCase):
    def test_needs_nasalization(self):
        for token in ('ni5', 'nê1', 'mia5', 'muêh8', 'moh4', 'ngou6', 'nah4', 'mui2'):
            self.assertTrue(needs_nasalization(token), token)

    def test_already_nasal_or_with_coda_is_left_alone(self):
        for token in ('nin5', 'nên1', 'mian5', 'muênh8', 'monh4', 'ngoun6', 'nanh4',   # 已鼻化
                      'mang1', 'ming5', 'nab4', 'mag8', 'mam1',                         # 辅音韵尾
                      'ng5', 'm7', 'hm2', 'hng6', 'ngh4', 'hngh8',                      # 成音节鼻音
                      'ba1', 'zui2', 'ha2'):                                            # 非鼻音声母
            self.assertFalse(needs_nasalization(token), token)


class TestOutputStyle(unittest.TestCase):
    """两种输出风格：鼻化韵（默认，nin5）与不带鼻化韵（ni5），可以无损互转。"""

    def test_known_values(self):
        from pypengim.syllable import nasalize, denasalize
        pairs = [('nin5', 'ni5'), ('mên2', 'mê2'), ('muênh8', 'muêh8'), ('monh4', 'moh4'),
                 ('ngoun6', 'ngou6'), ('nanh4', 'nah4'), ('muin2', 'mui2'), ('gia1*', 'gia1*'), ('nin5*', 'ni5*')]
        for nasal, plain in pairs:
            self.assertEqual(denasalize(nasal), plain)
            self.assertEqual(nasalize(plain), nasal)

    def test_untouched(self):
        from pypengim.syllable import nasalize, denasalize
        for token in ('mang1', 'ming5', 'nab4', 'mag8', 'mam1', 'mand1', 'ng5', 'm7', 'hm2', 'hngh8',
                      'ba1', 'zin1', 'zinh4', 'None', '，', 'A'):
            self.assertEqual(nasalize(token), token)
            self.assertEqual(denasalize(token), token)

    def test_round_trip_all_lexicon_tokens(self):
        from pypengim.syllable import nasalize, denasalize
        for path in data_files():
            for number, line, token in tokens_of(path):
                if needs_nasalization(token):   # 数据本身不合约定的，由 TestData 报告
                    continue
                self.assertEqual(nasalize(denasalize(token)), token, (os.path.basename(path), number, token))
                self.assertFalse(needs_nasalization(nasalize(denasalize(token))), token)


class TestData(unittest.TestCase):
    def test_vocab_and_accent_tables(self):
        for path in data_files():
            for number, line, token in tokens_of(path):
                self.assertFalse(needs_nasalization(token), '{}:{} {} 应写作带鼻化的形式 ({})'.format(
                    os.path.basename(path), number, token, line))

    def test_annotations(self):
        path = os.path.join(ROOT, 'tests', 'raw_annotation.txt')
        if not os.path.exists(path):
            self.skipTest('没有标注数据')
        with open(path, encoding='utf-8') as fr:
            for number, line in enumerate(fr, 1):
                if '|' not in line:
                    continue
                for item in line.rstrip('\r\n').split('|', 1)[1].split(' '):
                    if '@' in item:
                        token = item.rsplit('@', 1)[1]
                        self.assertFalse(needs_nasalization(token), 'raw_annotation.txt:{} {}'.format(number, item))

    def test_ipa_has_nasal_vowel(self):
        """标注的国际音标：鼻音声母之后的元音必须带鼻化符 (U+0303)。"""
        ann = os.path.join(ROOT, 'tests', 'annotation.txt')
        ipa = os.path.join(ROOT, 'tests', 'annotation_ipa.txt')
        if not (os.path.exists(ann) and os.path.exists(ipa)):
            self.skipTest('没有标注数据')
        with open(ann, encoding='utf-8') as fa, open(ipa, encoding='utf-8') as fi:
            for number, (a, i) in enumerate(zip(fa, fi), 1):
                pinyins = a.rstrip('\r\n').split('|')[-1].split(' ')
                phones = i.rstrip('\r\n').split('|')[-1].split(' ')
                self.assertEqual(len(pinyins), len(phones), number)
                for py, ph in zip(pinyins, phones):
                    m = SYLLABLE.match(py)
                    if not m or m.group(1) + m.group(2) in PURE_NASALS or m.group(2).endswith(CODA):
                        continue
                    self.assertIn('\u0303', unicodedata.normalize('NFD', ph), (number, py, ph))


if __name__ == '__main__':
    unittest.main()
