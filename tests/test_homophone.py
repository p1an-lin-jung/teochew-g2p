"""谐音字（网络谐音写法 -> 正字）的测试。"""
import os
import sys
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pypengim import PyPengIm  # noqa: E402
from pypengim.homophone import HomophoneConverter, parse_entry  # noqa: E402

CONV = HomophoneConverter()


class TestData(unittest.TestCase):
    def test_parse_entry(self):
        e = parse_entry('油渣果#油炸粿|油灼粿#iu5 za1 guê2#油条')
        self.assertEqual(e.word, '油渣果')
        self.assertEqual(e.standards, ('油炸粿', '油灼粿'))
        self.assertEqual(e.pinyin, 'iu5 za1 guê2')
        self.assertEqual(e.meaning, '油条')
        e = parse_entry('鸡#膣|腟|𡚦#zi1#女阴、阴道、屄（逼、B）')
        self.assertEqual(e.standards, ('膣', '腟', '𡚦'))
        self.assertEqual(len(e.readings), 1)
        self.assertIsNone(parse_entry('缺字段#只有两段'))

    def test_lookup(self):
        entries = CONV.lookup('矮')
        self.assertEqual({e.standard for e in entries}, {'哙', '会'})
        self.assertEqual(CONV.lookup('瓦')[0].standard, '我')
        self.assertEqual(CONV.lookup('不存在的谐音'), [])

    def test_latin_case_insensitive(self):
        self.assertEqual(CONV.lookup('BOY')[0].standard, '𠀾')


class TestConvert(unittest.TestCase):
    def test_single_and_words(self):
        self.assertEqual(CONV.convert('瓦'), '我')
        self.assertEqual(CONV.convert('瓦爱吕'), '我欲你')       # 长词优先：爱→欲
        self.assertEqual(CONV.convert('黄北吕'), '唔𧧸你')
        self.assertEqual(CONV.convert('朋友矮，勒食饱未'), '朋友哙，你食饱未')
        self.assertEqual(CONV.convert('瓦莫吕'), '我孬你')       # 瓦、莫、吕
        self.assertEqual(CONV.convert('瓦唔北吕'), '我唔𧧸你')     # 唔北 整词匹配

    def test_unchanged(self):
        self.assertEqual(CONV.convert('兵在精而不在多'), '兵在精而不在多')
        self.assertEqual(CONV.convert('I love before'), 'I love before')    # for 不匹配单词内部
        self.assertEqual(CONV.convert(''), '')

    def test_latin_word(self):
        self.assertEqual(CONV.convert('poor ball很好'), '肏母很好')
        self.assertEqual(CONV.convert('BOY莫'), '𠀾孬')

    def test_facade(self):
        tool = PyPengIm()
        self.assertEqual(tool.to_standard('黄北吕'), '唔𧧸你')
        python_homophone = tool.pinyin('瓦爱吕', homophone=True)['pinyin_seq']
        self.assertEqual(python_homophone, tool.pinyin('我欲你')['pinyin_seq'])
        self.assertEqual(len(tool.homophone_lookup('吕')), 1)


if __name__ == '__main__':
    unittest.main()