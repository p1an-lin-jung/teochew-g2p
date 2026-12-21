"""注音结果对象。"""
from dataclasses import dataclass, field
from typing import List

from . import romanization

UNKNOWN = 'None'     # 字典里没有的字符，读音记为 ['None']（沿用旧版输出格式）


@dataclass
class WordToken:
    """一个分词结果：词 + 每个字的候选读音。readings 与 word 的字一一对应（词典数据有误时可能对不上）。"""
    word: str
    readings: List[List[str]] = field(default_factory=list)

    @classmethod
    def from_list(cls, item):
        return cls(item[0], [list(r) for r in item[1:]])

    def to_list(self):
        """旧版格式：[词, [第1字读音...], [第2字读音...], ...]"""
        return [self.word] + [list(r) for r in self.readings]

    def map_readings(self, func):
        """对每个读音应用 func，返回新的 WordToken。"""
        return WordToken(self.word, [[func(py) for py in prons] for prons in self.readings])

    def aligned(self):
        """字数与读音数一致。"""
        return len(self.word) == len(self.readings)


@dataclass
class G2PResult:
    tokens: List[WordToken]
    surnames: List[WordToken] = field(default_factory=list)

    def pinyin_seq(self):
        """潮拼序列：空格分隔，多音字候选用 | 分隔，去掉 * 标记；没有读音的字原样输出该字。

        字数与读音数对不上的词（词典数据有误）无法逐字对应，没有读音的位置输出整个词。
        """
        result = []
        for token in self.tokens:
            aligned = token.aligned()
            for i, prons in enumerate(token.readings):
                if prons != [UNKNOWN]:
                    result.append('|'.join(py.replace('*', '') for py in prons))
                else:
                    result.append(token.word[i] if aligned else token.word)
        return ' '.join(result)

    def pairs(self):
        """[(字, 读音或 None), ...]。字数与读音数对不上的词整体作为一项。"""
        out = []
        for token in self.tokens:
            if not token.aligned():
                out.append((token.word, '|'.join('|'.join(p) for p in token.readings) or None))
                continue
            for ch, prons in zip(token.word, token.readings):
                reading = '|'.join(py.replace('*', '') for py in prons)
                out.append((ch, None if prons in ([UNKNOWN], []) else reading))
        return out

    def to_dict(self, scheme='pengim'):
        """旧版 pinyin() 的返回格式。'result' 始终是潮拼，'pinyin_seq' 按 scheme 输出。"""
        return {
            'result': [t.to_list() for t in self.tokens],
            'pinyin_seq': romanization.convert_between(self.pinyin_seq(), 'pengim', scheme),
            'surname_notice': [t.to_list() for t in self.surnames],
        }