"""读音预测（多音字消歧）策略。输入分好的词，输出 WordToken 列表，读音为府城音。

* RulePredictor：词典优先（潮汕话词表 / 常用词表 / 人名），查不到再按字取常用读音。
* ModelPredictor：g2pW 模型按整句上下文给出每个字的读音。
* HeteronymPredictor：列出每个字的全部读音（不消歧）。

词末的 # 表示按潮汕话词义读（如「生理#」读 sêng1 li2）。
"""
from .lexicon import word_readings
from .result import UNKNOWN, WordToken


def parse_words(word_list):
    """去掉空词，拆出 # 标记：['生理#', ' ', '好'] -> [('生理', True), ('好', False)]"""
    return [(w.rstrip('#'), w.endswith('#')) for w in word_list if w.strip()]


class Predictor:
    def __init__(self, lexicon):
        self.lexicon = lexicon

    def predict(self, word_list):
        raise NotImplementedError

    def char_fallback(self, ch):
        """单字常用读音，字典里没有时为 ['None']。"""
        return self.lexicon.char_reading(ch) or [UNKNOWN]


class RulePredictor(Predictor):
    PERSON_DICTS = ('word_person_real', 'word_person_synthetic')

    def _dict_order(self, teochew_sense):
        first = ('word_teochew', 'word_common') if teochew_sense else ('word_common', 'word_teochew')
        return first + self.PERSON_DICTS

    def predict(self, word_list):
        result = []
        for word, teochew_sense in parse_words(word_list):
            for name in self._dict_order(teochew_sense):
                if word in self.lexicon[name]:
                    readings = word_readings(self.lexicon[name][word])
                    break
            else:
                readings = [self.char_fallback(ch) for ch in word]
            result.append(WordToken(word, readings))
        return result


class ModelPredictor(Predictor):
    def __init__(self, lexicon, model_dir=None, auto_download=True):
        super().__init__(lexicon)
        self.model_dir = model_dir
        self.auto_download = auto_download
        self._model = None

    @property
    def model(self):
        """pypengim.g2pw.TeochewG2PW 实例，第一次使用时加载（必要时下载）。"""
        if self._model is None:
            from .g2pw import TeochewG2PW
            self._model = TeochewG2PW(self.model_dir, auto_download=self.auto_download)
        return self._model

    def predict(self, word_list):
        """把分好的词拼回整句交给模型，再按词切开。

        带 # 且在潮汕话词表里的词按词表读；模型给不出读音的字回退到字典，仍没有则为 'None'。
        """
        words = parse_words(word_list)
        preds = self.model.predict(''.join(w for w, _ in words)) if words else []
        result, pos = [], 0
        for word, teochew_sense in words:
            if teochew_sense and word in self.lexicon['word_teochew']:
                readings = word_readings(self.lexicon['word_teochew'][word])
            else:
                readings = [[preds[pos + k]] if preds[pos + k] else self.char_fallback(ch)
                            for k, ch in enumerate(word)]
            pos += len(word)
            result.append(WordToken(word, readings))
        return result


class HeteronymPredictor(Predictor):
    def predict_text(self, text):
        """逐字列出全部读音（含低频读音，带 * 标记）。# 被去掉；其它字符（含空格）各占一项，没有读音时为 []。"""
        return [WordToken(ch, [self.lexicon.all_char_readings(ch)]) for ch in text.replace('#', '')]

    def predict(self, word_list):
        return self.predict_text(''.join(w for w, _ in parse_words(word_list)))


__all__ = ['Predictor', 'RulePredictor', 'ModelPredictor', 'HeteronymPredictor', 'parse_words']
