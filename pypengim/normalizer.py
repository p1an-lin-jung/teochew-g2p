"""文本规范化（Text Normalization）：把数字、日期、时间、百分数、单位、符号等读成汉字。

基于 wetext（WeTextProcessing 的 WFST 规则，不依赖 Pynini），按上下文决定读法：
    价格是12.5元   -> 价格是十二点五元
    2026年12月20日 -> 二零二六年十二月二十日
    13812345678    -> 幺三八幺二三四五六七八
    涨了15%        -> 涨了百分之十五
规范化只改写需要读出来的部分，空格、分词用的 # 等原样保留。
"""
import re

_WHITESPACE = re.compile(r'(\s+)')


class TextNormalizer:
    """wetext 的薄封装，第一次使用时才加载模型。"""

    _default = None

    def __init__(self, lang='zh', **options):
        self.lang = lang
        self.options = options
        self._normalizer = None

    @classmethod
    def default(cls):
        if cls._default is None:
            cls._default = cls()
        return cls._default

    def _load(self):
        if self._normalizer is None:
            try:
                from wetext import Normalizer
            except ImportError as e:
                raise ImportError('文本规范化需要 wetext：pip install wetext') from e
            self._normalizer = Normalizer(lang=self.lang, operator='tn', **self.options)
        return self._normalizer

    def normalize(self, text):
        """规范化文本。空白是手动分词的分隔符，按空白切开后逐段处理，空白原样保留。"""
        if not text or not text.strip():
            return text
        normalizer = self._load()
        return ''.join(part if not part or part.isspace() else normalizer.normalize(part)
                       for part in _WHITESPACE.split(text))

    __call__ = normalize
