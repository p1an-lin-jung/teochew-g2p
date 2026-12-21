"""零散的工具函数：读词典、数字转汉字、音节拆成音素等。"""
import os

from .syllable import split_syllable

num_map = {
    '0': '零', '1': '【一 幺】', '2': '二', '3': '三', '4': '四', '5': '五', '6': '六', '7': '七', '8': '八', '9': '九'
}


# 将数字直接转为汉字，适用于年份、电话号、身份证号等情况，15->一五、幺五 ； 110->一一零、幺幺零
def num_to_chinese(num):
    return ''.join(num_map.get(ch, ch) for ch in num)


def num_to_chinese_smart(text):
    """文本规范化（wetext）：按上下文把数字、日期、百分数、单位等读成汉字，如 15 -> 十五、2026年 -> 二零二六年。"""
    from .normalizer import TextNormalizer
    return TextNormalizer.default().normalize(text)


def load_dict(dict_path=os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data', 'char_dict', 'char_main.txt')):
    """读取 ``键#值`` 格式的词典，跳过空行、% 注释和没有 # 的行。重复的键以后出现的为准。"""
    vocab = dict()
    with open(dict_path, 'r', encoding='utf-8') as fr:
        for line in fr:
            line = line.strip()
            if not line or line.startswith('%') or '#' not in line:
                continue
            left_item, right_item = line.split('#', maxsplit=1)
            vocab[left_item] = right_item
    return vocab


# 整合jieba库分割的词汇，因为遇到#会分割。
def preprocess_generator(input_gen):
    result = []
    for item in input_gen:
        if item == '#':
            # 将#与前一个词合并
            if result:
                result[-1] += '#'
        elif item == ' ':
            continue
        else:
            result.append(item)
    return result


def pinyin_to_phoneme(pinyin):
    """潮拼音节 -> "声母 韵母声调"，如 zui2 -> "z ui2"；零声母、成音节鼻音、不合法的音节原样返回。"""
    parts = split_syllable(pinyin)
    if parts is None or not parts[0]:
        return pinyin
    initial, final, tone, _ = parts
    return "{} {}{}".format(initial, final, tone)


def pinyin_to_phoneme_list(pinyin):
    """潮拼音节 -> [声母, 韵母, 声调]；零声母、成音节鼻音为 [韵母, 声调]；不合法的音节为 [原样]。"""
    parts = split_syllable(pinyin)
    if parts is None:
        return [pinyin]
    initial, final, tone, _ = parts
    return [initial, final, tone] if initial else [final, tone]
