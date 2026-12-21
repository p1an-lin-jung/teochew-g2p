"""
口音互转：任意口音 -> 任意口音（经府城音中转）。

府城 -> 某口音的转换在 ``pypengim/data/accent_convert/accent.yaml`` 里配置，按优先级：

1. 特例表 ``to_*.txt``：词级 ``词_府城读音#目标读音``，字级 ``字_府城音节#目标音节``；
2. 条件规则 ``rules.conditional``：限定声母（及声调）的韵母映射，如揭阳 b 声母 8 调 ig -> iag；
3. 总体规则 ``rules.finals``：韵母映射，如揭阳 ing -> êng，声母、声调不变；
4. 都没命中则与府城相同。

只能府城 -> 其它口音。要反过来或在两个非府城口音之间互转，需要先还原成府城音节：

* 知道汉字时（``convert_char``、``convert_word``）：用 (汉字, 本口音读音) 反查，
  对词典里全部 12000 多个 (字, 音) 的测试里 99.9% 能唯一还原。
* 只有音节时（``candidates``）：同一个音节可能对应多个府城音节，返回按字数排序的候选，
  仅作参考，不保证唯一。

口音代码：tc 府城、hs 现代府城、bh 枫凤、ky 揭阳、st 汕头、th 澄海、gz_c 金石-经典、gz_g 金石-泛、ap 庵埠。
"""
import collections
import os

import yaml

from . import DATA_DIR
from .syllable import split_syllable
from .utils import load_dict as _load_dict

_ACCENT_DIR = os.path.join(DATA_DIR, 'accent_convert')

BASE = 'tc'   # 中转用的基准口音：府城


class AccentConverter:
    """口音互转。第一次使用时才加载词典和映射表。

    lexicon: 共用的 LexiconStore（用于按字还原府城音），不传时自己建一个。
    """

    def __init__(self, lexicon=None):
        if lexicon is None:
            from .lexicon import LexiconStore
            lexicon = LexiconStore()
        self._lexicon = lexicon
        self._names = {BASE: '府城'}
        self._forward = {}          # 口音 -> 字级特例 {'字_府城音节': [目标音节, ...]}
        self._rules = {}            # 口音 -> (总体规则 {韵母: 韵母}, 条件规则 [(声母集, 声调集, {韵母: 韵母})])
        self._reverse = {}          # 口音 -> {(字, 目标音节): {府城音节, ...}}
        self._syllable_rev = {}     # 口音 -> {目标音节: Counter({府城音节: 字数})}
        self._word_rules = {}       # 口音 -> {词: [(府城读音列表, 目标读音候选列表), ...]}
        self._max_word_len = {}
        self._load_registry()

    # ---------------------------------------------------------------- 加载
    def _load_registry(self):
        with open(os.path.join(_ACCENT_DIR, 'accent.yaml'), 'r', encoding='utf-8') as fr:
            config = yaml.safe_load(fr)
        self._paths = {}
        for code, item in config.items():
            self._names[code] = item['name']
            self._paths[code] = item.get('path')
            self._rules[code] = self._parse_rules(code, item.get('rules') or {})

    @staticmethod
    def _parse_rules(code, rules):
        finals = {str(k): str(v) for k, v in (rules.get('finals') or {}).items()}
        conditional = []
        for item in rules.get('conditional') or []:
            if not item.get('initials') or not item.get('finals'):
                raise ValueError('accent.yaml {}: 条件规则必须同时写 initials 和 finals: {}'.format(code, item))
            tones = {str(t) for t in item.get('tones') or []}
            conditional.append(({str(i) for i in item['initials']}, tones,
                                {str(k): str(v) for k, v in item['finals'].items()}))
        return finals, conditional

    def accents(self):
        """返回 {口音代码: 口音名}，含府城。"""
        return dict(self._names)

    def _check(self, accent):
        if accent not in self._names:
            raise ValueError("未知口音: {}，可选: {}".format(accent, ', '.join(self._names)))

    def rules(self, accent):
        """该口音的规则：(总体规则 {府城韵母: 目标韵母}, 条件规则 [(声母集, 声调集, {府城韵母: 目标韵母})])。"""
        self._check(accent)
        finals, conditional = self._rules.get(accent, ({}, []))
        return dict(finals), list(conditional)

    def _vocab(self):
        """字 -> [府城音节, ...]（三个字表合并去重）。"""
        return self._lexicon.char_pronunciations()

    def _load_tables(self, accent):
        """读取口音表，拆成字级映射和词级映射。

        字级：``字_府城音节#目标音节``，多个目标用 | 分隔。
        词级：``词_府城读音#目标读音``，读音按字用空格分隔，每个字的多个候选用 | 分隔，
        如 ``家己_ga1 gi7#ga1 di7|li7``。只有整个词、且读音对得上时才生效。
        """
        chars, words = {}, collections.defaultdict(list)
        path = self._paths.get(accent)
        entries = _load_dict(os.path.join(_ACCENT_DIR, path)) if path else {}
        for key, value in entries.items():
            key, value = key.replace('*', ''), value.replace('*', '')
            head, _, tc = key.partition('_')
            if len(head) == 1 and ' ' not in tc:
                chars[key] = value.split('|')
                continue
            tc_syls, targets = tc.split(), [t.split('|') for t in value.split()]
            if len(head) != len(tc_syls) or len(head) != len(targets):
                raise ValueError('{}: 词级映射字数与读音数不一致: {}#{}'.format(self._paths[accent], key, value))
            words[head].append((tc_syls, targets))
        self._forward[accent] = chars
        self._word_rules[accent] = dict(words)
        if words:
            self._max_word_len[accent] = max(len(w) for w in words)

    def _forward_table(self, accent):
        if accent not in self._forward:
            self._load_tables(accent)
        return self._forward[accent]

    def _word_table(self, accent):
        """词 -> [(府城读音列表, 目标读音候选列表), ...]"""
        if accent == BASE:
            return {}
        if accent not in self._word_rules:
            self._load_tables(accent)
        return self._word_rules[accent]

    def _match_words(self, word, syllables, accent, side):
        """在 word 里从左到右做最长匹配，返回 {起始位置: (长度, 府城读音, 目标读音)}。

        side='tc'：syllables 是府城读音候选，规则的府城读音要在候选里；
        side='target'：syllables 是该口音读音候选，规则的目标读音要和候选有交集。
        """
        rules = self._word_table(accent)
        if not rules:
            return {}
        found, i = {}, 0
        while i < len(word):
            for length in range(min(self._max_word_len[accent], len(word) - i), 1, -1):
                hit = None
                for tc_syls, targets in rules.get(word[i:i + length], []):
                    cands = [set(x.replace('*', '') for x in s) for s in syllables[i:i + length]]
                    if side == 'tc':
                        ok = all(t in c for t, c in zip(tc_syls, cands))
                    else:
                        ok = all(set(t) & c for t, c in zip(targets, cands))
                    if ok:
                        hit = (length, tc_syls, targets)
                        break
                if hit:
                    found[i] = hit
                    i += length
                    break
            else:
                i += 1
        return found

    def convert_from_base(self, word, syllables, accent):
        """府城读音 -> 目标口音，先查词级映射，再按字转换。

        word 是汉字串，syllables 与汉字一一对应，每项是该字的府城读音候选列表。
        返回同样结构的列表（每项去重、保持顺序）。没有映射的读音原样保留。
        """
        self._check(accent)
        out = []
        for ch, prons in zip(word, syllables):
            merged = []
            for py in prons:
                plain = py.replace('*', '')
                targets = self._to_accent(ch, plain, accent)
                # 读音不变时原样保留（含 * 标记）
                for target in [py] if targets == [plain] else targets:
                    if target not in merged:
                        merged.append(target)
            out.append(merged)
        if accent == BASE:
            return out
        for start, (length, tc_syls, targets) in self._match_words(word, syllables, accent, 'tc').items():
            for k in range(length):
                pos = start + k
                merged = []
                for py in syllables[pos]:
                    if py.replace('*', '') == tc_syls[k]:
                        items = targets[k]
                    else:
                        items = self._to_accent(word[pos], py.replace('*', ''), accent)
                    for target in items:
                        if target not in merged:
                            merged.append(target)
                out[pos] = merged
        return out

    def word_to_base(self, word, syllables, from_accent):
        """某口音读音 -> 府城读音，先查词级映射，再按字还原。结构同 convert_from_base。"""
        self._check(from_accent)
        out = []
        for ch, prons in zip(word, syllables):
            merged = []
            for py in prons:
                for tc in self.to_base(ch, py, from_accent):
                    if tc not in merged:
                        merged.append(tc)
            out.append(merged)
        for start, (length, tc_syls, targets) in self._match_words(word, syllables, from_accent, 'target').items():
            for k in range(length):
                pos = start + k
                merged = []
                for py in syllables[pos]:
                    items = [tc_syls[k]] if py in targets[k] else self.to_base(word[pos], py, from_accent)
                    for tc in items:
                        if tc not in merged:
                            merged.append(tc)
                out[pos] = merged
        return out

    def _to_accent(self, ch, tc_syllable, accent):
        """府城 (字, 音节) -> 目标口音的音节列表：字级特例 > 规则 > 与府城相同。"""
        if accent == BASE:
            return [tc_syllable]
        return (self._forward_table(accent).get('{}_{}'.format(ch, tc_syllable))
                or [self.apply_rules(tc_syllable, accent)])

    def apply_rules(self, tc_syllable, accent):
        """只按规则（条件规则 > 总体规则）把府城音节转到目标口音，不看特例表。没有命中就原样返回。"""
        self._check(accent)
        if accent == BASE:
            return tc_syllable
        parts = split_syllable(tc_syllable)
        if parts is None:
            return tc_syllable
        initial, final, tone, _ = parts
        finals, conditional = self._rules.get(accent, ({}, []))
        for initials, tones, mapping in conditional:
            if initial in initials and (not tones or tone in tones) and final in mapping:
                return initial + mapping[final] + tone
        if final in finals:
            return initial + finals[final] + tone
        return tc_syllable

    def _reverse_table(self, accent):
        """(字, 该口音音节) -> 府城音节集合"""
        if accent not in self._reverse:
            rev = collections.defaultdict(set)
            for ch, prons in self._vocab().items():
                for tc in prons:
                    for target in self._to_accent(ch, tc, accent):
                        rev[(ch, target)].add(tc)
            self._reverse[accent] = rev
        return self._reverse[accent]

    def _syllable_table(self, accent):
        """该口音音节 -> Counter({府城音节: 词典里有多少个字这样对应})"""
        if accent not in self._syllable_rev:
            rev = collections.defaultdict(collections.Counter)
            for ch, prons in self._vocab().items():
                for tc in prons:
                    for target in self._to_accent(ch, tc, accent):
                        rev[target][tc] += 1
            self._syllable_rev[accent] = rev
        return self._syllable_rev[accent]

    # ---------------------------------------------------------------- 转换
    def to_base(self, ch, syllable, from_accent):
        """已知汉字时，把某口音的读音还原成府城音节列表（通常只有 1 个）。

        字不在词典里、或该读音不是这个字在这个口音下的读音时，退化为按音节候选还原；
        再不行就原样返回，不报错。
        """
        self._check(from_accent)
        if from_accent == BASE:
            return [syllable]
        exact = self._reverse_table(from_accent).get((ch, syllable))
        if exact:
            return sorted(exact)
        cands = self.candidates(syllable, from_accent)
        return cands or [syllable]

    def convert_char(self, ch, syllable, from_accent, to_accent):
        """单字转换：某口音的 (汉字, 读音) -> 另一个口音的读音列表（去重，保持顺序）。"""
        self._check(to_accent)
        result = []
        for tc in self.to_base(ch, syllable, from_accent):
            for target in self._to_accent(ch, tc, to_accent):
                if target not in result:
                    result.append(target)
        return result

    def convert_word(self, word, syllables, from_accent, to_accent):
        """词转换。word 是汉字串，syllables 与汉字一一对应，每项是该字在 from_accent 下的候选读音列表。

        返回与 syllables 同样结构的列表。非汉字（字长不匹配、候选为 None 等）原样保留。
        词级映射（如揭阳「家己」ga1 di7）在还原和转换两步都会生效。
        """
        self._check(from_accent)
        self._check(to_accent)
        base = self.word_to_base(word, syllables, from_accent)
        return self.convert_from_base(word, base, to_accent)

    def candidates(self, syllable, from_accent):
        """只有音节、不知道汉字时：返回可能的府城音节，按词典里对应的字数从多到少排序。"""
        self._check(from_accent)
        if from_accent == BASE:
            return [syllable]
        counter = self._syllable_table(from_accent).get(syllable)
        if not counter:
            return []
        return [py for py, _ in counter.most_common()]

    def convert_syllable(self, syllable, from_accent, to_accent, top=1):
        """只有音节时的粗略转换：取最可能的 top 个府城音节再转到目标口音。

        同一音节可能对应多个府城音节（反向多解约占 8%–27%，因口音而异），
        结果仅供参考；能提供汉字时请用 convert_char / convert_word。
        """
        self._check(to_accent)
        result = []
        for tc in self.candidates(syllable, from_accent)[:top] or [syllable]:
            # 没有汉字时，目标口音的写法取“对词典里这个府城音节的字最常见的写法”
            counter = collections.Counter()
            for ch, prons in self._vocab().items():
                if tc in prons:
                    for target in self._to_accent(ch, tc, to_accent):
                        counter[target] += 1
            for target, _ in counter.most_common(1) or [(tc, 0)]:
                if target not in result:
                    result.append(target)
        return result