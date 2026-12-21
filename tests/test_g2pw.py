"""模型模式（g2pW）测试。没装 onnxruntime 或本地没有模型时跳过（不在测试里下载）。

指定模型目录：PYPENGIM_MODEL_DIR=/path/to/model python -m pytest tests/test_g2pw.py
"""
import os

import pytest

pytest.importorskip('onnxruntime')
from pypengim import g2pw  # noqa: E402

if not g2pw.is_model_ready():
    pytest.skip('本地没有模型，先运行 python -m pypengim.g2pw download', allow_module_level=True)


@pytest.fixture(scope='module')
def tool():
    from pypengim import pyPengIm
    return pyPengIm(mode='model', auto_download=False)


def test_endpoints_order(monkeypatch):
    monkeypatch.delenv('HF_ENDPOINT', raising=False)
    assert g2pw._endpoints() == ['https://huggingface.co', 'https://hf-mirror.com']
    monkeypatch.setenv('HF_ENDPOINT', 'https://hf-mirror.com/')
    assert g2pw._endpoints() == ['https://hf-mirror.com', 'https://huggingface.co']


def test_predict_aligned():
    model = g2pw.TeochewG2PW(auto_download=False)
    text = '我在潮汕食粿条，爱食工夫茶。'
    preds = model(text)
    assert len(preds) == len(text)
    assert preds[7] is None and preds[-1] is None   # 标点
    assert preds[:4] == ['ua2', 'do6', 'diê5', 'suan1']


def test_same_format_as_rule(tool):
    text = '我在潮汕食粿条，爱食工夫茶。'
    model_out = tool.pinyin(text)
    rule_out = tool.pinyin(text, mode='rule')
    assert [item[0] for item in model_out['result']] == [item[0] for item in rule_out['result']]
    assert model_out['pinyin_seq'] == 'ua2 do6 diê5 suan1 ziah8 guê2 diou5 ， ain3 ziah8 gang1 hu1 dê5 。'


def test_accent_and_scheme(tool):
    assert tool.pinyin('我家己去', accent='ky')['pinyin_seq'] == 'ua2 ga1 di7|li7 ke3'
    assert tool.pinyin('水', scheme='pujn')['pinyin_seq'] == 'tsui2'


def test_unknown_chars(tool):
    assert tool.pinyin('*~')['result'] == [['*', ['None']], ['~', ['None']]]
    assert tool.pinyin('')['result'] == []


def test_bad_mode(tool):
    with pytest.raises(ValueError):
        tool.pinyin('潮州', mode='xxx')
