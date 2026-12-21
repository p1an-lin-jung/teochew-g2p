"""词典仓库：统一加载、缓存字表和词表，供注音、口音转换、拼音反查共用同一份数据。"""
import collections
import os

from . import DATA_DIR
from .utils import load_dict

# 名称 -> 包内路径（相对 pypengim/data/）
DICT_FILES = {
    'char_main': ('char_dict', 'char_main.txt'),
    'char_extension': ('char_dict', 'char_extension.txt'),
    'char_low_frequency': ('char_dict', 'char_low_frequency.txt'),
    'word_common': ('word_dict', 'word_common.txt'),
    'word_teochew': ('word_dict', 'word_teochew.txt'),
    'word_place': ('word_dict', 'word_place.txt'),
    'word_foreign_names': ('word_dict', 'word_foreign_names.txt'),
    'mandarin_to_teochew': ('word_dict', 'mandarin_to_teochew.txt'),
    'word_surname': ('word_dict', 'word_surname.txt'),
    'word_person_real': ('word_dict', 'word_Chinese_names.txt'),
    'word_person_synthetic': ('word_dict', 'word_Chinese_names_fake.txt'),
    'syllable_to_ipa': ('phonology', 'syllable_to_ipa.txt'),
}

# 历史词典：朝代、政权、民族、人名、官职、年号，开启后并入 word_common
HISTORY_FILES = (('word_dict', 'word_history.txt'), ('word_dict', 'word_reign_title.txt'))

# 单字读音的来源，按常用程度排序
CHAR_DICTS = ('char_main', 'char_extension', 'char_low_frequency')


def split_readings(value):
    """'a|b' -> ['a', 'b']"""
    return value.split('|')


def word_readings(value):
    """词表的值 -> 每个字的候选读音：'ga1 gi7|li7' -> [['ga1'], ['gi7', 'li7']]。

    没有空格的值视为单个读音（不按 | 拆），与旧版行为一致。
    """
    if ' ' in value:
        return [split_readings(v) for v in value.split(' ')]
    return [[value]]


class LexiconStore:
    """按需加载的词典集合。``store['char_main']`` 返回 {键: 值} 字典，第一次访问时才读文件。"""

    def __init__(self, history=False, data_dir=DATA_DIR):
        self.data_dir = data_dir
        self._paths = {name: os.path.join(data_dir, *parts) for name, parts in DICT_FILES.items()}
        self._extra = collections.defaultdict(list)
        if history:
            self._extra['word_common'] += [os.path.join(data_dir, *parts) for parts in HISTORY_FILES]
        self._loaded = {}
        self._char_prons = None

    def __contains__(self, name):
        return name in self._paths

    def __getitem__(self, name):
        if name not in self._loaded:
            data = load_dict(self._paths[name])
            for path in self._extra.get(name, ()):
                data.update(load_dict(path))
            self._loaded[name] = data
        return self._loaded[name]

    def names(self):
        return list(self._paths)

    # ---------------------------------------------------------------- 单字
    def char_reading(self, ch):
        """常用读音：先查主字表，再查扩展字表；都没有返回 None。"""
        for name in ('char_main', 'char_extension'):
            if ch in self[name]:
                return split_readings(self[name][ch])
        return None

    def all_char_readings(self, ch):
        """全部读音（主字表 + 扩展字表 + 低频字表），保留 * 标记，不去重。"""
        result = []
        for name in CHAR_DICTS:
            if ch in self[name]:
                result.extend(split_readings(self[name][ch]))
        return result

    def char_pronunciations(self):
        """{字: [府城读音...]}：三个字表合并、去掉 * 标记并去重，按字表顺序。只收单字。"""
        if self._char_prons is None:
            chars = collections.OrderedDict()
            for name in CHAR_DICTS:
                for ch, value in self[name].items():
                    if len(ch) != 1:
                        continue
                    prons = chars.setdefault(ch, [])
                    for py in split_readings(value):
                        py = py.replace('*', '')
                        if py not in prons:
                            prons.append(py)
            self._char_prons = chars
        return self._char_prons

    def is_known_char(self, ch):
        return ch in self['char_main'] or ch in self['char_extension']
