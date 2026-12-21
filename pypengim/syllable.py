import dataclasses
from dataclasses import dataclass

# 声母
__initials__ = [
    'b', 'bh', 'c', 'd', 'g',
    'gh', 'h', 'k', 'l', 'm',
    'n', 'ng', 'p', 'r', 's',
    't', 'z'
]

# 补充声母: 用于部分词汇，如英语iphone、汕头市区的“for”（肏母）
__pad_initials__ = [
    'f'
]

# 单元音
__single_vowel__ = [
    "a", "e", "i", "o", "u", "ê",
]

# 复合元音
__compound_vowel__ = [
    "ai", "ao", "ia", "iao", "io", "iu", "iou",
    "iê", "oi", "ou", "ua", "uai", "ui", "uê",
    "êi",
]

# 软腭鼻音（-ng）
__velar_nasal__ = [
    "ang", "eng", "iang", "ing", "iong", "iêng",
    "ong", "uang", "ung", "uêng", "êng",
]

# 软腭塞音（-g）
__velar_stop__ = [
    "ag", "eg", "iag", "ig", "iog", "iêg",
    "og", "uag", "ug", "uêg", "êg",
]

# 喉塞音（-h）
__glottal_stop__ = [
    "ah", "aih", "aoh", "eh",
    "iah", "iaoh", "ih", "ioh", "iuh", "iouh", "iêh",
    "oh", "oih", "uh", "uah", "uêh", "êh",
]

# 鼻化元音
__nasal_vowel__ = [
    "ain", "an", "en", "ian",
    "in", "iaon", 
    "ioun", "ion", "oin", "on", "iun",
    "oun", "uain", "uan", "uin", "ên",
    "uên", "aon",
    "iên"
]

# 鼻化喉塞音
__nasal_glottal_stop__ = [
    "anh", "aonh", "iaonh", "iounh", "uainh", "uanh", "ênh", "inh", "oinh", "onh", "uênh"
]

# 闭口韵 
__rhyme_with_a_labial_ending__ = [
    "am", "iam", "im", "om", "uam",
    "ab", "iab", "ib", "uab",
]

# 高化元音, 主要是现代府城音在读以下韵母时的特有变体: iam、iap、iau -> iem、ieb、ieu ; 其中 e 是 ê， 省略了小帽子，方便输入；在teochew-wild 标注中，ieu 仍然标注为 iou，因为听感上差不多。
__raised_vowel__ = [
    "iem", "ieb", "ieu"
]


# 潮安南部部分乡镇（金石、沙溪、龙湖）特有的：有时会将 o 读完 er，但不能认为所有 o 都读成 er。
__gimzieh__ = [
    'er', 'erh', 'ern'
]

# 补充韵母 êm， 用于注音英文字母 M，例词： MVP、MBA、M4、M16、MP3、MP4、MP5、MP7 等
__pad__finals__ = ['êm']

INITIALS = __initials__ + __pad_initials__
FINALS = (
    __single_vowel__
    + __compound_vowel__
    + __velar_nasal__
    + __velar_stop__
    + __glottal_stop__
    + __nasal_vowel__
    + __nasal_glottal_stop__
    + __rhyme_with_a_labial_ending__
    + __raised_vowel__
    + __gimzieh__
    + __pad__finals__
)

# 纯鼻音
NASALS = [
    'hm', 'hng', 'hngh', 'ngh', 'ng', 'm'
]

# 鼻音声母：其后的元音实际都带鼻化
NASAL_INITIALS = ('m', 'n', 'ng')
TONES = '12345678'


def split_syllable(pinyin):
    """把潮拼音节拆成 (声母, 韵母, 声调, 是否纯鼻音)。

    合法输入形如 ``zui2``、``ng5``；不合法（如非汉字字符、英文原词）返回 None。
    """
    if len(pinyin) < 2 or pinyin[-1] not in TONES:
        return None
    tone, body = pinyin[-1], pinyin[:-1]
    if body in NASALS:
        return '', body, tone, True
    if body[0] not in INITIALS:
        return '', body, tone, False
    k = 2 if body[:2] in ('bh', 'gh', 'ng') else 1
    return body[:k], body[k:], tone, False


@dataclass(frozen=True)
class Syllable:
    """一个潮拼音节（值对象）：声母 + 韵母 + 声调，可带低频标记 *。

    成音节鼻音（m、ng、hng 等）的声母为空，整体记在 final 里，syllabic_nasal 为 True。
    """
    initial: str
    final: str
    tone: str
    syllabic_nasal: bool = False
    low_freq: bool = False

    @classmethod
    def parse(cls, text):
        """解析 ``zui2``、``gia1*``。不是合法潮拼音节时返回 None。"""
        low_freq = text.endswith('*')
        parts = split_syllable(text[:-1] if low_freq else text)
        if parts is None:
            return None
        initial, final, tone, nasal = parts
        return cls(initial, final, tone, nasal, low_freq)

    @property
    def plain(self):
        """不带 * 标记的写法。"""
        return self.initial + self.final + self.tone

    @property
    def toneless(self):
        return self.initial + self.final

    @property
    def is_checked(self):
        """入声（-b -g -d -h 收尾）。"""
        return self.final.endswith(('b', 'g', 'd', 'h'))

    def replace(self, **changes):
        return dataclasses.replace(self, **changes)

    def nasalized(self):
        """鼻化韵写法：m / n / ng 声母后的元音带鼻化标记，如 ni5 -> nin5、muêh8 -> muênh8。"""
        final = self.final
        if self.syllabic_nasal or self.initial not in NASAL_INITIALS or not final or final.endswith(('n', 'nh')):
            return self
        if final.endswith('h'):
            return self.replace(final=final[:-1] + 'nh')
        if final[-1] in 'aeiouê':
            return self.replace(final=final + 'n')
        return self                     # 辅音韵尾 -ng -m -b -g -d 等

    def denasalized(self):
        """不带鼻化韵写法：去掉 m / n / ng 声母后的鼻化标记，如 nin5 -> ni5。nasalized 的逆操作。"""
        final = self.final
        if self.syllabic_nasal or self.initial not in NASAL_INITIALS:
            return self
        if final.endswith('nh'):
            return self.replace(final=final[:-2] + 'h')
        if final.endswith('n'):
            return self.replace(final=final[:-1])
        return self

    def __str__(self):
        return self.plain + ('*' if self.low_freq else '')


def _restyle(pinyin, nasal):
    syl = Syllable.parse(pinyin)
    if syl is None:
        return pinyin
    return str(syl.nasalized() if nasal else syl.denasalized())


def nasalize(pinyin):
    """鼻化韵写法（字符串版）：不合法的音节原样返回，保留末尾的 * 标记。见 Syllable.nasalized。"""
    return _restyle(pinyin, True)


def denasalize(pinyin):
    """不带鼻化韵写法（字符串版）。见 Syllable.denasalized。"""
    return _restyle(pinyin, False)
