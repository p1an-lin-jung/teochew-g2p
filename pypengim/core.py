"""PyPengIm：潮州话文本处理的门面类。

注音流程（每一步都是独立的组件，可单独使用）：

    文本规范化 TextNormalizer  ->  分词 Segmenter  ->  读音预测 Predictor（规则 / 模型 / 多音字）
    ->  口音转换 AccentConverter  ->  鼻化韵写法  ->  G2PResult（拼音方案、IPA 等输出）

词典由 LexiconStore 统一管理，注音、口音转换、拼音反查共用一份。
"""
import types

from . import romanization, utils, validity
from .accent import BASE, AccentConverter
from .lexicon import LexiconStore, split_readings
from .lookup import PinyinLookup
from .normalizer import TextNormalizer
from .predictor import HeteronymPredictor, ModelPredictor, RulePredictor
from .result import G2PResult, WordToken
from .segmenter import Segmenter
from .syllable import denasalize, nasalize


class PyPengIm:
    MODES = ('rule', 'model')

    # 旧属性名 -> 词典名，兼容外部代码（如 tool.vocab、tool.word_dict）
    _LEGACY_NAMES = {
        'vocab': 'char_main',
        'vocab_extension': 'char_extension',
        'low_fre_dict': 'char_low_frequency',
        'word_dict': 'word_common',
        'teochew_word_dict': 'word_teochew',
        'translation_dict': 'mandarin_to_teochew',
        'surname_dict': 'word_surname',
        'IPA_dict': 'syllable_to_ipa',
    }

    def __init__(self, history=False, mode='rule', model_dir=None, auto_download=True, nasal=True, normalize=True):
        """
        history: 是否启用中国历史词典（古代年号、政权、官职、人名、民族等）。
        mode: 'rule'（默认，词典 + jieba 分词消歧）或 'model'（g2pW 模型消歧，见 pypengim.g2pw）。
        model_dir: 模型目录，默认 ~/.cache/pypengim/teochew_g2pW_onnx（环境变量 PYPENGIM_MODEL_DIR 可改）。
        auto_download: 模型不存在时自动下载（huggingface.co 连不上时改用 hf-mirror.com）。
        nasal: 输出风格。True（默认）为鼻化韵写法，m / n / ng 声母后的元音带鼻化标记（ni5 写作 nin5）；
               False 为不带鼻化韵的写法（ni5）。两种写法一一对应，可用 pypengim.syllable.nasalize / denasalize 互转。
        normalize: 注音前是否做文本规范化（数字、日期、百分数、单位等读成汉字，基于 wetext）。
        """
        self._check_mode(mode)
        self.mode = mode
        self.nasal = nasal
        self.normalize = normalize

        self.lexicon = LexiconStore(history=history)
        self.segmenter = Segmenter(self.lexicon)
        self.normalizer = TextNormalizer.default()
        self._accent_converter = AccentConverter(self.lexicon)
        self.predictors = {
            'rule': RulePredictor(self.lexicon),
            'model': ModelPredictor(self.lexicon, model_dir, auto_download),
        }
        self._heteronym = HeteronymPredictor(self.lexicon)
        self._lookup = None
        self._homophone = None
        if mode == 'model':
            self.load_model()

    def __getattr__(self, name):
        lexicon = self.__dict__.get('lexicon')
        name = self._LEGACY_NAMES.get(name, name)
        if lexicon is not None and name in lexicon:
            return lexicon[name]
        raise AttributeError(f"'{self.__class__.__name__}' object has no attribute '{name}'")

    def _check_mode(self, mode):
        if mode not in self.MODES:
            raise ValueError("未知模式: {}，可选: {}".format(mode, ', '.join(self.MODES)))

    @staticmethod
    def _check_scheme(*schemes):
        for name in schemes:
            if name not in romanization.SCHEMES:
                raise ValueError("未知拼音方案: {}，可选: {}".format(name, ', '.join(romanization.SCHEMES)))

    def load_model(self):
        """加载（必要时先下载）g2pW 模型，返回 pypengim.g2pw.TeochewG2PW 实例。"""
        return self.predictors['model'].model

    # ---------------------------------------------------------------- 注音
    def convert(self, text, heteronym=False, accent='', auto_split=True, mode=None, nasal=None, normalize=None,
                homophone=False):
        """汉字转拼音，返回 G2PResult。参数同 pinyin()（没有 scheme，输出格式由 G2PResult 的方法决定）。"""
        mode = mode or self.mode
        self._check_mode(mode)
        if homophone:
            text = self.to_standard(text)
        if self.normalize if normalize is None else normalize:
            text = self.normalizer.normalize(text)
        text = text.upper()

        if heteronym:
            tokens = self._heteronym.predict_text(text)
        else:
            words = self.segmenter.words(text) if auto_split else text.split(' ')
            tokens = self.predictors[mode].predict(words)

        if accent and accent != BASE and accent in self._accent_converter.accents():
            tokens = [self._convert_token_accent(t, accent) for t in tokens]

        style = nasalize if (self.nasal if nasal is None else nasal) else denasalize
        tokens = [t.map_readings(style) for t in tokens]
        surnames = [t.map_readings(style) for t in self._find_surnames(text)]
        return G2PResult(tokens, surnames)

    def pinyin(self, text, heteronym=False, accent='', auto_split=True, scheme='pengim', mode=None, nasal=None,
               normalize=None, homophone=False):
        """汉字转拼音，返回 {'result', 'pinyin_seq', 'surname_notice'}。

        scheme: 输出的拼音方案，默认 'pengim'（潮拼）。可选值见 romanization.available_schemes()。
                'result' 字段始终保持潮拼，只有 'pinyin_seq' 会按 scheme 转换。
        mode: 'rule' / 'model'，不写时用实例的默认模式。模型模式下分词只用来组织输出和词级口音转换，
              读音由模型按整句上下文给出（府城音）；heteronym=True 时两种模式一样，列出所有读音。
        nasal: True 鼻化韵写法（nin5）/ False 不带鼻化韵（ni5），不写时用实例的默认值。'result' 与 'pinyin_seq' 都会按此输出。
        normalize: 是否先做文本规范化（如 2026年 -> 二零二六年），不写时用实例的默认值。
        homophone: 是否先把网络谐音字（如 瓦→我、吕→你）换成正字，默认否。见 homophone_converter()。
        """
        self._check_scheme(scheme)
        return self.convert(text, heteronym=heteronym, accent=accent, auto_split=auto_split, mode=mode,
                            nasal=nasal, normalize=normalize, homophone=homophone).to_dict(scheme)

    def cut(self, text):
        """注音用的分词结果（列表）。字典里没有的字符单独成词，# 并回前一个词。"""
        return self.segmenter.words(text)

    def sentence_cut(self, text):
        return self.segmenter.cut(text)

    def pinyin_optimize(self, word_list):
        """规则模式读音（旧接口，返回列表格式）。"""
        return [t.to_list() for t in self.predictors['rule'].predict(word_list)]

    def pinyin_model(self, word_list):
        """模型模式读音（旧接口，返回列表格式）。"""
        return [t.to_list() for t in self.predictors['model'].predict(word_list)]

    def _find_surnames(self, text):
        """找出文本里的姓氏及其读音。复姓优先（最长匹配），如「诸葛亮」只报「诸葛」。"""
        surnames = self.lexicon['word_surname']
        max_len = max((len(k) for k in surnames), default=1)
        result, i = [], 0
        while i < len(text):
            for length in range(min(max_len, len(text) - i), 0, -1):
                word = text[i:i + length]
                if word in surnames:
                    result.append(WordToken(word, [split_readings(s) for s in surnames[word].split(' ')]))
                    i += length
                    break
            else:
                i += 1
        return result

    # ---------------------------------------------------------------- 口音
    def accent_converter(self):
        """返回口音互转器，可直接调用 convert_char / convert_syllable / candidates 等。"""
        return self._accent_converter

    def _convert_token_accent(self, token, accent):
        if not token.aligned():           # 字数与读音数对不上（如词典数据有误），原样保留
            return token
        return WordToken(token.word, self._accent_converter.convert_from_base(token.word, token.readings, accent))

    def convert_accent(self, pinyin_list, accent):
        """府城音 -> 目标口音（列表格式）。每个分词结果内先匹配词级特例（如揭阳「家己」），其余按字转换。"""
        return [self._convert_token_accent(WordToken.from_list(item), accent).to_list() for item in pinyin_list]

    def convert_accent_between(self, word, pinyin_seq, from_accent, to_accent, nasal=None):
        """口音互转：把 from_accent 口音下 word 的读音，转成 to_accent 口音。

        word 是汉字串；pinyin_seq 是与汉字一一对应的潮拼序列（空格分隔，多音字候选用 | 分隔），
        可以是任意口音的读音，只要和 from_accent 一致。返回同样格式的字符串。
        口音代码见 accent_converter().accents()：tc 府城、hs 现代府城、bh 枫凤、ky 揭阳、st 汕头、th 澄海、gz_c / gz_g 金石、ap 庵埠。
        已知汉字时能精确还原（词典里 99.9% 的 (字,音) 可唯一还原）；word 与读音数量对不上时抛 ValueError。
        输入可以是鼻化韵或不带鼻化韵的写法；输出按 nasal（不写时用实例默认值）。
        """
        syllables = [[nasalize(py) for py in token.split('|')] for token in pinyin_seq.split(' ')]
        if len(word) != len(syllables):
            raise ValueError("汉字数 {} 与读音数 {} 不一致".format(len(word), len(syllables)))
        converted = self._accent_converter.convert_word(word, syllables, from_accent, to_accent)
        style = nasalize if (self.nasal if nasal is None else nasal) else denasalize
        return ' '.join('|'.join(style(py) for py in item) if item else syl
                        for item, syl in zip(converted, pinyin_seq.split(' ')))

    def single_query(self, single_char):
        """查询单个字在各地口音下的全部读音：{口音名: [字, [读音...]]}。"""
        if len(single_char) != 1 or not self.lexicon.is_known_char(single_char):
            return None
        token = self._heteronym.predict_text(single_char)[0]
        result = {}
        for code, name in self._accent_converter.accents().items():
            result[name] = token.to_list() if code == BASE else self._convert_token_accent(token, code).to_list()
        return result

    # ---------------------------------------------------------------- 谐音字
    def homophone_converter(self):
        """返回谐音字转换器 pypengim.homophone.HomophoneConverter（第一次使用时才读表）。"""
        if self._homophone is None:
            from .homophone import HomophoneConverter
            self._homophone = HomophoneConverter()
        return self._homophone

    def to_standard(self, text):
        """网络谐音字 -> 正字，如 '瓦爱吕' -> '我欲你'。谐音字和正字相同时不变。"""
        return self.homophone_converter().convert(text)

    def homophone_lookup(self, word):
        """谐音字（或词）的解释：[{word 谐音字, standard 首选正字, standards 全部正字, pinyin, meaning}]。"""
        return [e.to_dict() for e in self.homophone_converter().lookup(word)]

    # ---------------------------------------------------------------- 拼音合法性
    @staticmethod
    def is_valid_syllable(text):
        """是否为合法的潮拼音节（声母 + 韵母 + 声调 0–8，入声只能用 4、8 调）。规则见 pypengim.validity。"""
        return validity.is_valid(text)

    @staticmethod
    def check_syllable(text):
        """检查音节，返回 (是否合法, 原因)；合法时原因为 None。"""
        return validity.check(text)

    # ---------------------------------------------------------------- 拼音反查
    def pinyin_lookup(self):
        """返回拼音反查器 PinyinLookup（第一次使用时建索引）。"""
        if self._lookup is None:
            self._lookup = PinyinLookup(self.lexicon, self._accent_converter, nasal=self.nasal)
        return self._lookup

    def lookup(self, text, limit=50, fuzzy_coda=True, accent_fuzzy=True):
        """拼音反查（类似输入法）：输入潮拼，返回候选字词。

        声调可省；ee 表示 ê；鼻化韵两种写法都认；按 accent.yaml 做口音模糊（如揭阳 gêng 能查到府城 ging 的字）；
        -m/-ng、-b/-g 韵尾模糊（fuzzy_coda）。可以不加空格连续输入，如 'suantao' -> 汕头。
        返回 {'segments': 切分, 'words': [Candidate], 'chars': [(音节, [Candidate])]}，详见 pypengim.lookup。
        """
        return self.pinyin_lookup().search(text, limit=limit, fuzzy_coda=fuzzy_coda, accent_fuzzy=accent_fuzzy)

    # ---------------------------------------------------------------- 输出格式
    def to_scheme(self, pinyin_seq, scheme='pengim', from_scheme='pengim'):
        """拼音方案互转：把 from_scheme 写的拼音序列（空格分隔，多音字用 | 分隔）转成 scheme。

        不写 from_scheme 时，输入按潮拼处理。任意两个方案之间都可以互转，内部经潮拼中转。
        scheme / from_scheme 可选: pengim(潮拼)、dieghv(潮语拼音)、fielde(斐尔德)、puj(白话字，符号声调)、
        pujn(白话字，数字声调)、pujs(白话字，上标声调)、ggn(家己人)、ggns(家己人，上标声调)、chen(陈恩泉)。
        反向解析时，无法识别的音节原样保留。
        """
        self._check_scheme(scheme, from_scheme)
        return romanization.convert_between(pinyin_seq, from_scheme, scheme)

    def to_IPA(self, pinyin_seq, blank=True):
        """潮拼序列 -> 国际音标列表，每项的声母、韵母、声调用空格分隔（blank=False 时不分隔）。"""
        sep = ' ' if blank else ''
        ipa = self.lexicon['syllable_to_ipa']

        def one(py):
            return sep.join(ipa.get(ph, ph) for ph in utils.pinyin_to_phoneme_list(py))
        return ['|'.join(one(py) for py in token.split('|')) for token in pinyin_seq.split(' ')]

    @staticmethod
    def from_IPA(ipa):
        """国际音标 -> 潮拼（to_IPA 的逆操作）。

        ipa 可以是单个音标音节（字符串，空格可有可无，如 'ts ui ˥˧'、'tsui˥˧'），
        也可以是 to_IPA 返回的列表（每项可含 | 分隔的多音候选）。无法识别的返回 None（列表时对应项为 None）。
        """
        from .ipa import ipa_to_pengim

        def one(item):
            return '|'.join(ipa_to_pengim(py) or '' for py in item.split('|')) or None
        if isinstance(ipa, (list, tuple)):
            return [one(item) for item in ipa]
        return one(ipa)

    def to_phoneme(self, pinyin_seq):
        """潮拼序列 -> 音素列表（"声母 韵母声调"），便于 MFA 等工具训练。"""
        return ['|'.join(utils.pinyin_to_phoneme(py) for py in token.split('|')) for token in pinyin_seq.split(' ')]

    # ---------------------------------------------------------------- 口语
    def to_oral(self, text, auto_split=True):
        """把普通话词汇换成更地道的潮汕话词汇，换过的词后面加 #。"""
        if isinstance(text, (list, types.GeneratorType)):
            word_list = text
        elif isinstance(text, str):
            word_list = self.segmenter.plain_cut(text) if auto_split else text.split(' ')
        else:
            return None
        mapping = self.lexicon['mandarin_to_teochew']
        return ' '.join(mapping[word] + '#' if word in mapping else word for word in word_list)

    def add_word_mapping(self, user_mapping: dict):
        self.lexicon['mandarin_to_teochew'].update(user_mapping)


pyPengIm = PyPengIm      # 旧类名