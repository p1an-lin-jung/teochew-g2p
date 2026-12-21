"""分词：独立的 jieba 分词器实例，加载本项目的用户词典，不影响调用方的全局 jieba。"""
import os

from . import DATA_DIR
from .utils import preprocess_generator

USERDICT = os.path.join(DATA_DIR, 'word_dict', 'jieba_userdict.txt')


class Segmenter:
    def __init__(self, lexicon, userdict=USERDICT):
        self.lexicon = lexicon
        self.userdict = userdict
        self._tokenizer = None

    @property
    def tokenizer(self):
        """jieba.Tokenizer 实例，第一次分词时才初始化。"""
        if self._tokenizer is None:
            import jieba
            tokenizer = jieba.Tokenizer()
            tokenizer.load_userdict(self.userdict)
            self._tokenizer = tokenizer
        return self._tokenizer

    def cut(self, text):
        """注音用的分词：字典里没有的字符（标点、符号、#）单独成词。返回生成器，# 与空格是独立的 token。"""
        spaced = ''.join(ch if self.lexicon.is_known_char(ch) else ' {} '.format(ch) for ch in text)
        return self.tokenizer.cut(spaced)

    def words(self, text):
        """注音用的分词结果：# 并回前一个词（如 生理#），去掉空格。"""
        return preprocess_generator(self.cut(text))

    def plain_cut(self, text):
        """普通分词（与 jieba.cut 相同，只是带上本项目的用户词典）。"""
        return self.tokenizer.cut(text)
