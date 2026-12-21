"""国际音标与潮拼的互转（音标表在 data/phonology/syllable_to_ipa.txt）。

反向转换 ipa_to_pengim() 把 to_IPA 的输出还原成潮拼，空格可有可无：

    'ts ui ˥˧'  -> zui2
    'tsui˥˧'    -> zui2
    'tʰ iep ˥'  -> tieb8
    'ŋ ˥'       -> ng5
    'hŋ ˧˥'     -> hng6

声调符号 ˥ 同时表示 5 调和入声 8 调：入声韵（-b/-g/-h 收尾）还原成 8，其余为 5。
无法识别的写法返回 None。
"""
import os
import unicodedata

from . import DATA_DIR

_IPA_FILE = os.path.join(DATA_DIR, 'phonology', 'syllable_to_ipa.txt')
_TABLES = None


def _load_tables():
    """按小节读取音标表，返回 (声母 {音标: 潮拼}, 韵母 {音标: 潮拼}, 声调 {音标: [声调, ...]})。"""
    global _TABLES
    if _TABLES is not None:
        return _TABLES
    sections = {'声母': {}, '韵母': {}, '纯鼻音': {}, '声调': {}}
    section = None
    with open(_IPA_FILE, encoding='utf-8') as fr:
        for line in fr:
            line = line.strip()
            if not line:
                continue
            if line.startswith('%'):
                for name in sections:
                    if line.startswith('% ' + name):
                        section = name
                        break
                else:
                    section = None
                continue
            if section is None or '#' not in line:
                continue
            key, value = line.split('#', 1)
            value = unicodedata.normalize('NFC', value)
            if section == '声调':       # 5 调和 8 调都记作 ˥，保留多个候选
                sections[section].setdefault(value, []).append(key)
            else:
                sections[section][value] = key
    initials = dict(sections['声母'])
    finals = dict(sections['韵母'])
    finals.update(sections['纯鼻音'])
    finals['m'] = 'm'       # 自成音节鼻音 m、ng：表里记在声母小节，这里补进韵母
    finals['ŋ'] = 'ng'
    _TABLES = (initials, finals, sections['声调'])
    return _TABLES


def _tone_symbols(tones):
    return set(''.join(tones))


def _is_entering(pengim):
    """入声：-b、-h 收尾，或 -g 收尾但不是 -ng（自成音节 ngh 算入声，ng、hng 不算）。"""
    return pengim.endswith(('b', 'h')) or (pengim.endswith('g') and not pengim.endswith('ng'))


def ipa_to_pengim(text):
    """一个音标音节 -> 潮拼音节（含声调）；无法识别返回 None。空格可有可无。"""
    if not text:
        return None
    text = unicodedata.normalize('NFC', text)
    body = ''.join(text.split())
    initials, finals, tones = _load_tables()
    tone_symbols = _tone_symbols(tones)

    # 末尾连续的音标声调符号
    i = len(body)
    while i > 0 and body[i - 1] in tone_symbols:
        i -= 1
    body, tone_ipa = body[:i], body[i:]
    if not body or tone_ipa not in tones:
        return None

    # 声母（可空）+ 韵母；优先匹配较长的声母
    candidates = [''] + sorted(initials, key=len, reverse=True)
    for ini_ipa in candidates:
        if ini_ipa and not body.startswith(ini_ipa):
            continue
        fin_ipa = body[len(ini_ipa):]
        if fin_ipa in finals:
            pengim = initials.get(ini_ipa, '') + finals[fin_ipa]
            choices = tones[tone_ipa]
            if len(choices) > 1:    # ˥ 兼作 5 调和入声 8 调
                tone = '8' if _is_entering(pengim) else '5'
            else:
                tone = choices[0]
            return pengim + tone
    return None