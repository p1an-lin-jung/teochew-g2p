"""pyPengIm：潮州话（潮汕话）文本处理工具。

    from pypengim import PyPengIm
    tool = PyPengIm()
    tool.pinyin('潮汕人食糜')

数据文件放在包内的 ``pypengim/data/``，与当前工作目录无关。
模型模式（``PyPengIm(mode='model')``）另需 onnxruntime、numpy，首次使用时自动下载模型。
各模块按需加载：只用 ``pypengim.accent`` / ``pypengim.romanization`` / ``pypengim.syllable`` 时不会加载 jieba、wetext。
"""
import os

DATA_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'data')

# 对外名称 -> (模块, 属性)
_EXPORTS = {
    'PyPengIm': ('core', 'PyPengIm'),
    'pyPengIm': ('core', 'PyPengIm'),       # 旧类名
    'AccentConverter': ('accent', 'AccentConverter'),
    'LexiconStore': ('lexicon', 'LexiconStore'),
    'Segmenter': ('segmenter', 'Segmenter'),
    'TextNormalizer': ('normalizer', 'TextNormalizer'),
    'Syllable': ('syllable', 'Syllable'),
    'WordToken': ('result', 'WordToken'),
    'G2PResult': ('result', 'G2PResult'),
    'RulePredictor': ('predictor', 'RulePredictor'),
    'ModelPredictor': ('predictor', 'ModelPredictor'),
    'HeteronymPredictor': ('predictor', 'HeteronymPredictor'),
    'PinyinLookup': ('lookup', 'PinyinLookup'),
    'HomophoneConverter': ('homophone', 'HomophoneConverter'),
    'validity': ('validity', None),
}
_MODULES = ('romanization', 'utils', 'accent', 'core', 'syllable', 'g2pw', 'lexicon', 'segmenter', 'normalizer',
            'result', 'predictor', 'lookup', 'validity', 'ipa', 'homophone')

__all__ = list(_EXPORTS) + ['romanization', 'utils', 'DATA_DIR']
__version__ = '0.2.0'


def __getattr__(name):
    import importlib
    if name in _EXPORTS:
        module, attr = _EXPORTS[name]
        mod = importlib.import_module('.' + module, __name__)
        return mod if attr is None else getattr(mod, attr)
    if name in _MODULES:
        return importlib.import_module('.' + name, __name__)
    raise AttributeError("module 'pypengim' has no attribute '{}'".format(name))