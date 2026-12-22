"""潮汕话网络谐音字 -> 正字。

数据在 pypengim/data/word_dict/homophone_substitution.txt，每行：
谐音字#正字#拼音#普通话释义
正字可以有多个候选，用 | 分隔；拼音每个音节的候选也用 | 分隔。

    from pypengim.homophone import HomophoneConverter
    conv = HomophoneConverter()
    conv.convert('瓦爱吕')            # '我爱你'
    conv.convert('甲吕浪呆')          # '佮你朖代'
    conv.lookup('瓦')                 # [HomophoneEntry(...)]
    conv.scan('瓦爱吕')               # 逐个匹配，最长优先

谐音字里不少本来也是常用字（爱、无、地、公……），convert() 会把它们全按谐音改掉，
只适合处理确实用谐音写的文本。
"""
import os
from dataclasses import dataclass
from typing import Tuple

from . import DATA_DIR

DATA_FILE = os.path.join(DATA_DIR, 'word_dict', 'homophone_substitution.txt')


@dataclass(frozen=True)
class HomophoneEntry:
    word: str                       # 谐音字
    standards: Tuple[str, ...]      # 正字候选
    readings: Tuple[Tuple[str, ...], ...]   # 每个音节的读音候选
    meaning: str = ''

    @property
    def standard(self):
        """首选正字。"""
        return self.standards[0] if self.standards else self.word

    @property
    def pinyin(self):
        """拼音，音节之间用空格，音节内多候选用 | 分隔。"""
        return ' '.join('|'.join(r) for r in self.readings)

    def to_dict(self):
        return {'word': self.word, 'standards': list(self.standards), 'standard': self.standard,
                'pinyin': self.pinyin, 'meaning': self.meaning}


def _is_ascii_letter(ch):
    return ch.isascii() and ch.isalpha()


def parse_entry(line):
    """解析一行。格式不对返回 None。"""
    parts = line.strip().split('#')
    if len(parts) != 4:
        return None
    word, standards, pinyin, meaning = (p.strip() for p in parts)
    if not word:
        return None
    readings = tuple(tuple(alt for alt in tok.split('|') if alt) for tok in pinyin.split())
    return HomophoneEntry(word, tuple(s for s in standards.split('|') if s), readings, meaning)


class HomophoneConverter:
    def __init__(self, path=DATA_FILE):
        self._entries = {}          # 谐音字 -> [HomophoneEntry, ...]
        self._lower = {}            # 小写谐音字（拉丁字母）-> 原谐音字
        with open(path, encoding='utf-8') as f:
            for line in f:
                s = line.strip()
                if not s or s.startswith('%'):
                    continue
                entry = parse_entry(s)
                if entry is None:
                    continue
                self._entries.setdefault(entry.word, []).append(entry)
                if entry.word.isascii():
                    self._lower[entry.word.lower()] = entry.word
        self._max_len = max((len(k) for k in self._entries), default=0)

    @property
    def words(self):
        return list(self._entries)

    def lookup(self, word):
        """谐音字（或词）对应的全部条目。拉丁字母不分大小写。"""
        if word in self._entries:
            return list(self._entries[word])
        key = self._lower.get(word.lower())
        return list(self._entries[key]) if key else []

    def _match(self, text, i, length):
        """位置 i 起长度为 length 的串是否是一个谐音字，是则返回该条目列表。

        拉丁字母开头的谐音字（boy、for、poor ball 等）要求前后不紧挨着字母，避免误匹配英文单词内部。
        """
        piece = text[i:i + length]
        entries = self._entries.get(piece)
        if entries is None and piece.isascii():
            key = self._lower.get(piece.lower())
            entries = self._entries.get(key) if key else None
        if not entries:
            return None
        word = entries[0].word
        if _is_ascii_letter(word[0]) and i > 0 and _is_ascii_letter(text[i - 1]):
            return None
        end = i + length
        if _is_ascii_letter(word[-1]) and end < len(text) and _is_ascii_letter(text[end]):
            return None
        return entries

    def scan(self, text):
        """在文本里找谐音字（最长优先，匹配后跳过），逐个产出 (位置, 谐音字, 条目列表)。"""
        i = 0
        n = len(text)
        while i < n:
            for length in range(min(self._max_len, n - i), 0, -1):
                entries = self._match(text, i, length)
                if entries:
                    yield i, entries[0].word, entries
                    i += length
                    break
            else:
                i += 1

    def convert(self, text):
        """把文本里的谐音字换成首选正字。谐音字和正字相同的部分不变。"""
        out = []
        last = 0
        for start, word, entries in self.scan(text):
            if start < last:
                continue
            out.append(text[last:start])
            standard = entries[0].standard
            out.append(standard)
            last = start + len(word)
        out.append(text[last:])
        return ''.join(out)
