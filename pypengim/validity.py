"""潮拼合法性检查。

音节 =（声母）+ 韵母 + 声调：

* 声母（18 个）：b、p、bh、m、d、t、n、l、z、c、s、r、g、k、gh、ng、h，允许零声母。
  f、j、q、v、w、x、y 不在方案内（输入时 x 会先转成 s）。
* 韵母：须在 pypengim.syllable 的 FINALS（元音韵、鼻化韵、入声韵等）或 NASALS（自成音节鼻音 m、ng、hm、hng 等）之内。
* 声调：0–8，0 为轻声，任何音节都可以用。
  入声（-h、-b、-g 收尾，-ng 不算）只能用 4、8 调；其余舒声、鼻化韵、成音节鼻音只能用 1、2、3、5、6、7 调。

     from pypengim.validity import check, is_valid
     is_valid('zui2')        # True
     check('ziu4')           # (False, '非入声音节不能带 4、8 调')
     check('big1')           # (False, '入声音节只能带 4、8 调')
"""
from .syllable import FINALS, NASALS, split_syllable

# 本方案使用的声母（不含补充声母 f）
SCHEME_INITIALS = ('b', 'p', 'bh', 'm', 'd', 't', 'n', 'l', 'z', 'c', 's', 'r', 'g', 'k', 'gh', 'ng', 'h')
UNUSED_LETTERS = 'fjqvyw'          # 不作声母用的字母（x 输入时转成 s，不在此列）
ENTERING_TONES = ('4', '8')
NORMAL_TONES = ('1', '2', '3', '5', '6', '7')
NEUTRAL_TONE = '0'
TONE_DIGITS = '012345678'


def normalize(text):
    """输入便利处理：去首尾空白、转小写，x 转为 s。"""
    return text.strip().lower().replace('x', 's')


def is_entering(final):
    """入声韵：-h、-b、-g 收尾；-ng 是鼻韵尾，不算。自成音节鼻音 ngh、hngh 也算入声。"""
    return final.endswith(('h', 'b')) or (final.endswith('g') and not final.endswith('ng'))


def parse(text, tone_required=True):
    """把音节拆成 (声母, 韵母, 声调, 是否自成音节鼻音)；不合法返回 None。声调可为 0（轻声）。

    tone_required=False 时允许省略声调，此时声调为 None（拼音反查用）。
    """
    text = normalize(text)
    if not text:
        return None
    has_tone = text[-1] in TONE_DIGITS
    if not has_tone and tone_required:
        return None
    body = text[:-1] if has_tone else text
    parts = split_syllable(body + '1')
    if parts is None:
        return None
    initial, final, _, nasal = parts
    return initial, final, (text[-1] if has_tone else None), nasal


def check(text, tone_required=True):
    """检查一个音节，返回 (是否合法, 原因)；合法时原因为 None。"""
    text = normalize(text)
    if not text:
        return False, '空音节'
    has_tone = text[-1] in TONE_DIGITS
    if not has_tone:
        if text[-1].isdigit():
            return False, '声调只能是 0–8'
        if tone_required:
            return False, '缺少声调（0–8）'
    body = text[:-1] if has_tone else text
    if not body:
        return False, '缺少韵母'
    if body[0] in UNUSED_LETTERS:
        return False, '声母 {} 不在方案内（可用声母：{}）'.format(body[0], '、'.join(SCHEME_INITIALS))
    parts = split_syllable(body + '1')
    if parts is None:
        return False, '无法识别的音节'
    initial, final, _, nasal = parts
    if initial and initial not in SCHEME_INITIALS:
        return False, '声母 {} 不在方案内（可用声母：{}）'.format(initial, '、'.join(SCHEME_INITIALS))
    if final not in FINALS and final not in NASALS:
        return False, '韵母 {} 不在方案范围内'.format(final)
    if not has_tone:
        return True, None
    tone = text[-1]
    if tone == NEUTRAL_TONE:
        return True, None
    if is_entering(final):
        if tone not in ENTERING_TONES:
            return False, '入声音节只能带 4、8 调（或轻声 0）'
    elif tone not in NORMAL_TONES:
        return False, '非入声音节不能带 4、8 调'
    return True, None


def is_valid(text, tone_required=True):
    """是否为合法的潮拼音节。"""
    return check(text, tone_required=tone_required)[0]
