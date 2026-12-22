"""潮州话文本处理工具的本地网页界面（纯 Python 标准库，无需 Gradio）。

    python gui_server.py            # 浏览器打开 http://127.0.0.1:7860

前端在 gui.html，这里只提供 /api 接口。
"""
import json
import os
import sys
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from pypengim import PyPengIm, romanization, syllable, utils, validity

HERE = os.path.dirname(os.path.abspath(__file__))
pinyin_tool = PyPengIm()

accent_dict = pinyin_tool.accent_converter().accents()      # {代码: 名称}，含府城
reversed_accent_dict = {value: key for key, value in accent_dict.items()}
scheme_dict = romanization.available_schemes()              # 展示名 -> 方案代码，默认潮拼
reversed_scheme_dict = {value: key for key, value in scheme_dict.items()}
default_scheme_name = scheme_dict['pengim']
mode_dict = {'规则': 'rule', '模型': 'model'}
nasal_dict = {'鼻化韵（nin5）': True, '不带鼻化韵（ni5）': False}
default_nasal_name = '鼻化韵（nin5）'


def auto_segment(input_text):
    # 先做文本规范化（数字、日期等读成汉字），再按注音用的分词规则切分
    return " ".join(pinyin_tool.cut(pinyin_tool.normalizer.normalize(input_text)))


def manual_segment(input_text):
    return " ".join(input_text.split(' '))


def single_char_query(input_text):
    if not input_text.strip():
        return ""
    result_dict = pinyin_tool.single_query(input_text.strip()[0])
    if result_dict is None:
        return "字典里没有这个字：" + input_text.strip()[0]
    return "\n".join("{}: {}".format(k, v) for k, v in result_dict.items())


def _convert(input_text, location, mode_name, nasal_name):
    return pinyin_tool.convert(input_text, accent=reversed_accent_dict[location], auto_split=False,
                               mode=mode_dict[mode_name], nasal=nasal_dict[nasal_name])


def _zi_at(result, render):
    """按注音结果逐字输出 字@读音；没有读音的字符原样输出。"""
    return " ".join(ch if reading is None else ch + '@' + render(reading) for ch, reading in result.pairs())


def to_ipa(input_text, location, seq_only, mode_name='规则', nasal_name=default_nasal_name):
    result = _convert(input_text, location, mode_name, nasal_name)
    if seq_only:
        return "\n".join(pinyin_tool.to_IPA(result.pinyin_seq(), blank=False))
    return _zi_at(result, lambda reading: pinyin_tool.to_IPA(reading, blank=False)[0])


def process_text(input_text, location, seq_only, scheme_name=default_scheme_name, mode_name='规则',
                 nasal_name=default_nasal_name):
    result = _convert(input_text, location, mode_name, nasal_name)
    scheme = reversed_scheme_dict[scheme_name]
    if seq_only:
        return pinyin_tool.to_scheme(result.pinyin_seq(), scheme)
    return _zi_at(result, lambda reading: pinyin_tool.to_scheme(reading, scheme))


def convert_between(han, pinyin_seq, from_accent_name, to_accent_name, from_scheme_name, to_scheme_name,
                    nasal_name=default_nasal_name):
    han = han.replace(' ', '').replace('#', '')
    pinyin_seq = pinyin_seq.strip()
    if not pinyin_seq:
        return ""
    try:
        from_scheme_code = reversed_scheme_dict[from_scheme_name]
        if from_scheme_code == 'pengim':        # 潮拼输入时 ee 表示 ê
            pinyin_seq = pinyin_seq.replace('ee', 'ê')
        chaopeng = pinyin_tool.to_scheme(pinyin_seq, 'pengim', from_scheme=from_scheme_code)
        from_accent = reversed_accent_dict[from_accent_name]
        to_accent = reversed_accent_dict[to_accent_name]
        if han and from_accent != to_accent:
            chaopeng = pinyin_tool.convert_accent_between(han, chaopeng, from_accent, to_accent,
                                                          nasal=nasal_dict[nasal_name])
        elif from_accent != to_accent:
            return "口音互转需要同时填写汉字，且汉字个数要和读音个数一致"
        else:
            style = syllable.nasalize if nasal_dict[nasal_name] else syllable.denasalize
            chaopeng = ' '.join('|'.join(style(py) for py in tok.split('|')) for tok in chaopeng.split(' '))
        return pinyin_tool.to_scheme(chaopeng, reversed_scheme_dict[to_scheme_name])
    except ValueError as e:
        return str(e)


def invalid_reason(text):
    """输入里第一个不合法音节的原因；都合法时返回空字符串。"""
    for chunk in text.replace("'", ' ').replace('-', ' ').split():
        ok, reason = validity.check(chunk, tone_required=False)
        if not ok:
            return "「{}」{}".format(chunk, reason)
    return ""


def pinyin_lookup(text, fuzzy_coda, accent_fuzzy):
    text = text.strip()
    if not text:
        return {'error': ''}
    r = pinyin_tool.lookup(text, limit=40, fuzzy_coda=fuzzy_coda, accent_fuzzy=accent_fuzzy)
    if not r['segments']:
        return {'error': "无法识别为合法的潮拼音节：" + text + " " + invalid_reason(text)}
    return {
        'segments': [list(seg) for seg in r['segments'][:3]],
        'words': [{'text': c.text, 'pinyin': c.pinyin, 'note': '' if c.match == 0 else c.match_name}
                  for c in r['words']],
        'chars': [[syl, [{'text': c.text, 'pinyin': c.pinyin, 'note': '' if c.match == 0 else c.match_name}
                         for c in cands]] for syl, cands in r['chars']],
    }


# 韵母分类，沿用 pypengim/syllable.py 的分组
FINAL_GROUPS = [
    ('单元音', '__single_vowel__'),
    ('复合元音', '__compound_vowel__'),
    ('鼻音韵尾 -ng', '__velar_nasal__'),
    ('塞音韵尾 -g', '__velar_stop__'),
    ('喉塞音 -h', '__glottal_stop__'),
    ('鼻化元音', '__nasal_vowel__'),
    ('鼻化喉塞音', '__nasal_glottal_stop__'),
    ('闭口韵 -m/-b', '__rhyme_with_a_labial_ending__'),
    ('高化元音', '__raised_vowel__'),
    ('金石 er', '__gimzieh__'),
    ('补充韵母', '__pad__finals__'),
]


def char_table():
    """字符表：每项 {kind 类型, group 分类, py 潮拼, ipa 国际音标}，供前端筛选、点击复制。"""
    from pypengim import syllable
    ipa = {'声母': {}, '韵母': {}, '纯鼻音': {}, '声调': {}}
    section = None
    ipa_path = os.path.join(HERE, 'pypengim', 'data', 'phonology', 'syllable_to_ipa.txt')
    with open(ipa_path, encoding='utf-8') as f:
        for line in f:
            line = line.strip()
            if line.startswith('%'):
                section = next((s for s in ipa if line.startswith('% ' + s)), None)
                continue
            if section and '#' in line:
                key, value = line.split('#', 1)
                ipa[section][key] = value

    items = []
    for ini in syllable.INITIALS:
        group = '补充声母' if ini in syllable.__pad_initials__ else '声母'
        items.append({'kind': '声母', 'group': group, 'py': ini, 'ipa': ipa['声母'].get(ini, ini if ini == 'f' else '')})
    for group, attr in FINAL_GROUPS:
        for fin in getattr(syllable, attr):
            items.append({'kind': '韵母', 'group': group, 'py': fin, 'ipa': ipa['韵母'].get(fin, '')})
    for nas in syllable.NASALS:
        items.append({'kind': '纯鼻音', 'group': '纯鼻音', 'py': nas,
                      'ipa': ipa['纯鼻音'].get(nas) or ipa['声母'].get(nas, '')})
    for tone in '12345678':
        items.append({'kind': '声调', 'group': '声调', 'py': tone, 'ipa': ipa['声调'].get(tone, '')})
    items.append({'kind': '声调', 'group': '声调', 'py': '0', 'ipa': '', 'note': '轻声'})
    used = sorted({ch for item in items for ch in item['ipa'] if not ch.isspace()})
    for ch in used:
        items.append({'kind': 'IPA 单字符', 'group': 'IPA 单字符', 'py': '', 'ipa': ch})
    items.append({'kind': '符号', 'group': '符号', 'py': 'ê', 'ipa': ''})
    return {'items': items, 'groups': [g for g, _ in FINAL_GROUPS]}


def handle(action, d):
    if action == 'segment':
        return {'text': auto_segment(d['text']) if d.get('auto') else manual_segment(d['text'])}
    if action == 'translate':
        if d.get('auto'):
            return {'text': pinyin_tool.to_oral(d['text'])}
        return {'text': pinyin_tool.to_oral(d['text'].split(' '))}
    if action == 'normalize':
        return {'text': utils.num_to_chinese_smart(d['text'])}
    if action == 'standard':
        return {'text': pinyin_tool.to_standard(d['text'])}
    if action == 'num':
        return {'text': utils.num_to_chinese(d['text'])}
    if action == 'single':
        return {'text': single_char_query(d['text'])}
    if action == 'pinyin':
        return {'text': process_text(d['text'], d['location'], d['seq_only'], d['scheme'], d['mode'], d['nasal'])}
    if action == 'ipa':
        return {'text': to_ipa(d['text'], d['location'], d['seq_only'], d['mode'], d['nasal'])}
    if action == 'convert':
        return {'text': convert_between(d['han'], d['seq'], d['from_accent'], d['to_accent'],
                                        d['from_scheme'], d['to_scheme'], d['nasal'])}
    if action == 'lookup':
        return pinyin_lookup(d['text'], d['fuzzy_coda'], d['accent_fuzzy'])
    if action == 'chars':
        return char_table()
    if action == 'options':
        return {
            'accents': list(reversed_accent_dict), 'schemes': list(reversed_scheme_dict),
            'modes': list(mode_dict), 'nasals': list(nasal_dict),
            'defaults': {'accent': '府城', 'scheme': default_scheme_name, 'mode': '规则', 'nasal': default_nasal_name},
        }
    raise ValueError('未知操作: ' + action)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, fmt, *args):
        pass

    def _send(self, code, body, content_type):
        data = body.encode('utf-8') if isinstance(body, str) else body
        self.send_response(code)
        self.send_header('Content-Type', content_type)
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.end_headers()
        self.wfile.write(data)

    def do_GET(self):
        if self.path.split('?')[0] in ('/', '/index.html'):
            with open(os.path.join(HERE, 'gui.html'), encoding='utf-8') as f:
                return self._send(200, f.read(), 'text/html; charset=utf-8')
        self._send(404, 'not found', 'text/plain; charset=utf-8')

    def do_POST(self):
        if self.path != '/api':
            return self._send(404, 'not found', 'text/plain; charset=utf-8')
        try:
            length = int(self.headers.get('Content-Length', 0))
            d = json.loads(self.rfile.read(length).decode('utf-8'))
            result = handle(d.get('action'), d)
            self._send(200, json.dumps(result, ensure_ascii=False), 'application/json; charset=utf-8')
        except Exception as e:      # 出错时把原因显示在结果里
            self._send(200, json.dumps({'text': '出错：{}: {}'.format(type(e).__name__, e)}, ensure_ascii=False),
                       'application/json; charset=utf-8')


def main():
    host = os.environ.get('HOST', '127.0.0.1')
    port = int(sys.argv[1]) if len(sys.argv) > 1 else int(os.environ.get('PORT', 7860))
    server = ThreadingHTTPServer((host, port), Handler)
    print('http://{}:{}'.format(host, port))
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


if __name__ == '__main__':
    main()