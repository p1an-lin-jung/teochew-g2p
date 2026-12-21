"""拼音反查（类似输入法）：输入潮拼，查出对应的字和词。

思路参考输入法的“拼写派生”：词典里只存一种标准读音（这里是府城音），再用一组派生规则
生成各种可接受的输入写法，输入时按派生后的写法匹配。本模块的派生规则：

* 声调可省：``ziu`` 匹配 ziu1/ziu2/...；写了声调就只匹配该声调。
* ``ee`` 表示 ê：``deeng`` = dêng。
* 鼻化韵两种写法都认：``ni`` 与 ``nin`` 等价（m / n / ng 声母后）。
* 口音模糊：按 accent.yaml 的规则和特例，把每个字的府城音转成各地口音，作为额外写法。
  如「京」府城 ging1，揭阳 gêng1，输入 ``geeng`` 也能查到。
* 韵尾模糊（可关）：-m 与 -ng、-b 与 -g、-nd 与 -ng、-d 与 -g 不区分。

结果排序：完全匹配 > 口音写法匹配 > 韵尾模糊匹配；同等匹配时主字表 > 扩展字表 > 低频读音。
"""
import collections
import re
from dataclasses import dataclass

from .accent import BASE
from .lexicon import CHAR_DICTS, split_readings, word_readings
from . import validity
from .syllable import Syllable, denasalize, nasalize

WORD_DICTS = ('word_common', 'word_teochew', 'word_place')
FUZZY_CODAS = (('nd', 'ng'), ('d', 'g'), ('m', 'ng'), ('b', 'g'))
DELIMITERS = re.compile(r"[\s'\-]+")
MAX_SYLLABLE_LEN = 8

EXACT, ACCENT, FUZZY = 0, 1, 2          # 匹配程度，数值越小越好
MATCH_NAMES = {EXACT: '完全匹配', ACCENT: '口音写法', FUZZY: '韵尾模糊'}


def normalize_input(text):
    """输入写法统一：小写、x -> s、ee -> ê。"""
    return validity.normalize(text).replace('ee', 'ê')


def _loose_final(final):
    for src, dst in FUZZY_CODAS:
        if final.endswith(src):
            return final[:-len(src)] + dst
    return final


@dataclass(frozen=True)
class _Key:
    strict: str     # 去声调、去鼻化标记后的写法
    loose: str      # 再做韵尾模糊
    tone: str


def _key(syl):
    syl = syl.denasalized()
    final = syl.final if syl.syllabic_nasal else _loose_final(syl.final)
    return _Key(syl.toneless, syl.initial + final, syl.tone)


def parse_query_syllable(text):
    """解析一个输入音节，返回 (_Key, 是否写了声调)；不合法（见 pypengim.validity）时返回 None。"""
    text = normalize_input(text)
    parts = validity.parse(text, tone_required=False) if validity.is_valid(text, tone_required=False) else None
    if parts is None:
        return None
    initial, final, tone, nasal = parts
    syl = Syllable(initial, final, tone or '1', nasal)
    return _key(syl), tone is not None


@dataclass
class Candidate:
    text: str           # 字或词
    pinyin: str         # 府城读音（空格分隔）
    match: int          # EXACT / ACCENT / FUZZY
    score: tuple        # 排序用，越小越靠前
    via: str = ''       # 口音写法匹配时，是哪个口音的读法

    @property
    def match_name(self):
        name = MATCH_NAMES[self.match]
        return '{}（{}）'.format(name, self.via) if self.via else name


class PinyinLookup:
    """拼音反查器。

    lexicon: LexiconStore；accent_converter: AccentConverter；accents: 参与口音模糊的口音代码，默认全部；
    fuzzy_coda: 韵尾模糊（-m/-ng、-b/-g 等）；accent_fuzzy: 口音模糊；nasal: 输出读音是否用鼻化韵写法。
    """

    def __init__(self, lexicon, accent_converter, accents=None, fuzzy_coda=True, accent_fuzzy=True, nasal=True):
        self.lexicon = lexicon
        self.converter = accent_converter
        names = accent_converter.accents()
        self.accents = [a for a in (accents or names) if a != BASE]
        self.fuzzy_coda = fuzzy_coda
        self.accent_fuzzy = accent_fuzzy
        self.nasal = nasal
        self._variant_cache = {}
        self._char_index = None
        self._word_index = None

    # ---------------------------------------------------------------- 索引
    def _variants(self, ch, reading):
        """(字, 府城读音) 的所有可接受写法：[(_Key, 口音代码)]，府城本身记为 BASE。"""
        cache_key = (ch, reading)
        if cache_key not in self._variant_cache:
            out, seen = [], set()
            todo = [(reading, BASE)] + [(v, acc) for acc in self.accents
                                        for v in self.converter._to_accent(ch, reading, acc)]
            for text, acc in todo:
                syl = Syllable.parse(text)
                if syl is None:
                    continue
                key = _key(syl)
                if (key.strict, key.tone) not in seen:
                    seen.add((key.strict, key.tone))
                    out.append((key, acc))
            self._variant_cache[cache_key] = out
        return self._variant_cache[cache_key]

    def _build_char_index(self):
        index = collections.defaultdict(list)       # loose -> [(字, 府城读音, _Key, 口音, 来源排序)]
        seen = set()
        for rank, name in enumerate(CHAR_DICTS):
            for ch, value in self.lexicon[name].items():
                if len(ch) != 1:
                    continue
                for pos, py in enumerate(split_readings(value)):
                    plain = py.rstrip('*')
                    if (ch, plain) in seen:
                        continue
                    seen.add((ch, plain))
                    order = (rank * 2 + py.endswith('*'), pos)
                    for key, acc in self._variants(ch, plain):
                        index[key.loose].append((ch, plain, key, acc, order))
        return index

    def _build_word_index(self):
        index = collections.defaultdict(list)       # 首字 loose -> [(词, [每个字的府城读音候选], 来源排序)]
        for rank, name in enumerate(WORD_DICTS):
            for word, value in self.lexicon[name].items():
                readings = [[py.rstrip('*') for py in prons] for prons in word_readings(value)]
                if len(word) < 2 or len(word) != len(readings):
                    continue
                firsts = {key.loose for py in readings[0] for key, _ in self._variants(word[0], py)}
                for loose in firsts:
                    index[loose].append((word, readings, rank))
        return index

    @property
    def char_index(self):
        if self._char_index is None:
            self._char_index = self._build_char_index()
        return self._char_index

    @property
    def word_index(self):
        if self._word_index is None:
            self._word_index = self._build_word_index()
        return self._word_index

    # ---------------------------------------------------------------- 匹配
    def _options(self, fuzzy_coda, accent_fuzzy):
        return (self.fuzzy_coda if fuzzy_coda is None else fuzzy_coda,
                self.accent_fuzzy if accent_fuzzy is None else accent_fuzzy)

    @staticmethod
    def _grade(query, has_tone, key, acc, opts):
        """一个输入音节与一个写法的匹配程度，不匹配返回 None。opts = (韵尾模糊, 口音模糊)。"""
        fuzzy_coda, accent_fuzzy = opts
        if (has_tone and key.tone != query.tone) or (acc != BASE and not accent_fuzzy):
            return None
        if key.strict == query.strict:
            return EXACT if acc == BASE else ACCENT
        if fuzzy_coda and key.loose == query.loose:
            return FUZZY
        return None

    def _match_reading(self, query, has_tone, ch, reading, opts):
        """(字, 府城读音) 能否匹配输入音节：返回 (匹配程度, 口音) 或 None。"""
        best = None
        for key, acc in self._variants(ch, reading):
            grade = self._grade(query, has_tone, key, acc, opts)
            if grade is not None and (best is None or grade < best[0]):
                best = (grade, '' if acc == BASE else acc)
        return best

    def _style(self, reading):
        return nasalize(reading) if self.nasal else denasalize(reading)

    def search_chars(self, syllable, limit=None, fuzzy_coda=None, accent_fuzzy=None):
        """单个音节 -> 候选字。fuzzy_coda / accent_fuzzy 不写时用实例的设置。"""
        parsed = parse_query_syllable(syllable)
        if parsed is None:
            return []
        query, has_tone = parsed
        opts = self._options(fuzzy_coda, accent_fuzzy)
        best = {}
        for ch, plain, key, acc, order in self.char_index.get(query.loose, ()):
            grade = self._grade(query, has_tone, key, acc, opts)
            if grade is None:
                continue
            score = (grade,) + order
            if ch not in best or score < best[ch].score:     # 同一个字只保留匹配最好的读音
                best[ch] = Candidate(ch, self._style(plain), grade, score,
                                     self._accent_name(acc) if grade != EXACT and acc != BASE else '')
        result = sorted(best.values(), key=lambda c: c.score)
        return result[:limit] if limit else result

    def search_words(self, syllables, limit=None, fuzzy_coda=None, accent_fuzzy=None):
        """多个音节 -> 候选词（字数与音节数相同）。"""
        parsed = [parse_query_syllable(s) for s in syllables]
        if len(parsed) < 2 or None in parsed:
            return []
        opts = self._options(fuzzy_coda, accent_fuzzy)
        first, first_tone = parsed[0]
        found = {}
        for word, readings, rank in self.word_index.get(first.loose, ()):
            if len(word) != len(parsed) or word in found:
                continue
            total, chosen, vias = 0, [], []
            for ch, prons, (query, has_tone) in zip(word, readings, parsed):
                best = None
                for py in prons:
                    m = self._match_reading(query, has_tone, ch, py, opts)
                    if m is not None and (best is None or m[0] < best[0][0]):
                        best = (m, py)
                if best is None:
                    break
                (grade, acc), py = best
                total += grade
                chosen.append(py)
                if acc and grade == ACCENT:
                    vias.append(acc)
            else:
                match = max(EXACT if not vias else ACCENT, FUZZY if total > len(vias) else EXACT)
                via = '、'.join(dict.fromkeys(self._accent_name(a) for a in vias))
                found[word] = Candidate(word, ' '.join(self._style(p) for p in chosen), match, (total, rank), via)
        result = sorted(found.values(), key=lambda c: c.score)
        return result[:limit] if limit else result

    def _accent_name(self, code):
        return self.converter.accents().get(code, code)

    # ---------------------------------------------------------------- 切分
    def segment(self, text, max_results=5):
        """把连续输入切成音节，如 'dieziu' -> [['die', 'ziu']]。

        空格、' 和 - 是显式分隔符。返回若干种切法（音节最少的优先），每种是音节列表；切不开时返回 []。
        """
        chunks = [c for c in DELIMITERS.split(normalize_input(text)) if c]
        if not chunks:
            return []
        per_chunk = [self._segment_chunk(c, max_results) for c in chunks]
        if any(not p for p in per_chunk):
            return []
        results = [[]]
        for options in per_chunk:
            results = [r + o for r in results for o in options][:max_results]
        return results

    def _is_syllable(self, text):
        parsed = parse_query_syllable(text)
        return parsed is not None and parsed[0].loose in self.char_index

    def _segment_chunk(self, chunk, max_results):
        n = len(chunk)
        best = [None] * (n + 1)          # best[i] = chunk[i:] 的切法列表（音节数最少的若干种）
        best[n] = [[]]
        for i in range(n - 1, -1, -1):
            options = []
            for j in range(min(n, i + MAX_SYLLABLE_LEN), i, -1):
                end = j + 1 if j < n and chunk[j] in validity.TONE_DIGITS else j
                piece = chunk[i:end]
                if best[end] and self._is_syllable(piece):
                    options += [[piece] + rest for rest in best[end]]
            unique = {tuple(o): o for o in options}
            best[i] = sorted(unique.values(), key=len)[:max_results]
        return best[0]

    # ---------------------------------------------------------------- 入口
    def search(self, text, limit=50, fuzzy_coda=None, accent_fuzzy=None):
        """输入一串拼音，返回 {'segments': 切分, 'words': 候选词, 'chars': [(音节, 候选字), ...]}。

        words 是整串匹配的词（汇总各种切法，如 ziu 也会按 zi u 查词）；chars 是最优切法下每个音节的候选字。
        fuzzy_coda: 韵尾模糊；accent_fuzzy: 口音模糊。不写时用实例的设置。
        """
        opts = dict(fuzzy_coda=fuzzy_coda, accent_fuzzy=accent_fuzzy)
        segments = self.segment(text)
        if not segments:
            return {'segments': [], 'words': [], 'chars': []}
        words = {}
        for seg in segments:
            for cand in self.search_words(seg, **opts):
                if cand.text not in words or cand.score < words[cand.text].score:
                    words[cand.text] = cand
        best = segments[0]
        return {
            'segments': segments,
            'words': sorted(words.values(), key=lambda c: c.score)[:limit],
            'chars': [(s, self.search_chars(s, limit, **opts)) for s in best],
        }