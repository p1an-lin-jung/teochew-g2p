import gradio as gr
from pypengim import PyPengIm
from pypengim import utils
from pypengim import romanization, syllable, validity

pinyin_tool = PyPengIm()

accent_dict = pinyin_tool.accent_converter().accents()      # {代码: 名称}，含府城
reversed_accent_dict = {value: key for key, value in accent_dict.items()}

# 拼音方案：展示名 -> 方案代码，默认潮拼
scheme_dict = romanization.available_schemes()
reversed_scheme_dict = {value: key for key, value in scheme_dict.items()}
default_scheme_name = scheme_dict['pengim']

# 转换模式：规则（词典 + 分词）/ 模型（g2pW，首次使用时自动下载）
mode_dict = {'规则': 'rule', '模型': 'model'}

# 输出风格：m / n / ng 声母后是否写鼻化韵（默认写，做 TTS 声韵母拆分时更准确）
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
    result = []
    for k, v in result_dict.items():
        result.append(k+':')
        result.append(str(v))
        result.append('\n')
    return "".join(result)

def number_conversion_0(input_text):    
    return utils.num_to_chinese(input_text)

def number_conversion_1(input_text):
    return utils.num_to_chinese_smart(input_text)
    
def clear_all():
    return "", "", ""

def restrip(text):
    text=text.replace(' ','')
    text=text.replace('#','')
    return text

def _convert(input_text, location, mode_name, nasal_name):
    return pinyin_tool.convert(input_text, accent=reversed_accent_dict[location], auto_split=False,
                               mode=mode_dict[mode_name], nasal=nasal_dict[nasal_name])

def _zi_at(result, render):
    """按注音结果逐字输出 字@读音；没有读音的字符原样输出。render 把潮拼读音转成要显示的写法。"""
    return " ".join(ch if reading is None else ch + '@' + render(reading) for ch, reading in result.pairs())

def to_ipa(input_text, location, return_seq, mode_name='规则', nasal_name=default_nasal_name):
    result = _convert(input_text, location, mode_name, nasal_name)
    if return_seq:
        return pinyin_tool.to_IPA(result.pinyin_seq(), blank=False)
    return _zi_at(result, lambda reading: pinyin_tool.to_IPA(reading, blank=False)[0])

def process_text(input_text, location, return_seq, scheme_name=default_scheme_name, mode_name='规则',
                 nasal_name=default_nasal_name):
    result = _convert(input_text, location, mode_name, nasal_name)
    scheme = reversed_scheme_dict[scheme_name]
    if return_seq:
        return pinyin_tool.to_scheme(result.pinyin_seq(), scheme)
    return _zi_at(result, lambda reading: pinyin_tool.to_scheme(reading, scheme))

def convert_between(han, pinyin_seq, from_accent_name, to_accent_name, from_scheme_name, to_scheme_name,
                    nasal_name=default_nasal_name):
    """口音互转 + 拼音方案互转：读音按“源拼音方案”解析成潮拼，转口音后再按“目标拼音方案”输出。"""
    han = restrip(han)
    pinyin_seq = pinyin_seq.strip()
    if not pinyin_seq:
        return ""
    try:
        chaopeng = pinyin_tool.to_scheme(pinyin_seq, 'pengim', from_scheme=reversed_scheme_dict[from_scheme_name])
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

def auto_translate(text):
    return pinyin_tool.to_oral(text)

def manual_translate(text):
    return pinyin_tool.to_oral(text.split(" "))

def _candidate(c):
    note = '' if c.match == 0 else '〔{}〕'.format(c.match_name)
    return '{}<sub>{}</sub>{}'.format(c.text, c.pinyin, note)

def invalid_reason(text):
    """找出输入里第一个不合法的音节，返回原因；都合法时返回空字符串。"""
    for chunk in text.replace("'", ' ').replace('-', ' ').split():
        ok, reason = validity.check(chunk, tone_required=False)
        if not ok:
            return "「{}」{}".format(chunk, reason)
    return ""

def pinyin_lookup(text, fuzzy_coda, accent_fuzzy):
    """拼音反查：输入潮拼，列出候选词和每个音节的候选字。"""
    text = text.strip()
    if not text:
        return ""
    r = pinyin_tool.lookup(text, limit=40, fuzzy_coda=fuzzy_coda, accent_fuzzy=accent_fuzzy)
    if not r['segments']:
        return "无法识别为合法的潮拼音节：" + text + "\n\n" + invalid_reason(text)
    lines = ["**切分**：" + " / ".join(" ".join(seg) for seg in r['segments'][:3])]
    if len(r['segments'][0]) > 1:
        lines.append("**词**：" + ("　".join(_candidate(c) for c in r['words']) or "（词典里没有对应的词）"))
    for syl, cands in r['chars']:
        lines.append("**{}**：{}".format(syl, "　".join(_candidate(c) for c in cands) or "（无）"))
    return "\n\n".join(lines)

with gr.Blocks() as demo:
    gr.Markdown("### 潮州话文本处理工具")
    gr.Markdown("输入文本，选择地区，先进行分词，然后根据分词结果进行拼音转换")
    input_text = gr.Textbox(label="输入文本①")
    
    with gr.Row():
        return_type = gr.Dropdown(
                choices=[False,True],
                label="是否只输出纯拼音序列",
                value=False
        )

        location = gr.Dropdown(
                choices=reversed_accent_dict.keys(),
                label="地区选择",
                value="府城"
        )

        scheme = gr.Dropdown(
                choices=list(reversed_scheme_dict.keys()),
                label="拼音方案（国际音标请点“转国际音标”）",
                value=default_scheme_name
        )

        mode = gr.Dropdown(
                choices=list(mode_dict.keys()),
                label="转换模式（模型：g2pW 整句消歧，首次使用自动下载）",
                value="规则"
        )

        nasal_style = gr.Dropdown(
                choices=list(nasal_dict.keys()),
                label="m/n/ng 后的写法（鼻化韵更适合 TTS 声韵母拆分）",
                value=default_nasal_name
        )

    with gr.Row():
        num_conv_btn_1 = gr.Button("文本规范化（数字、日期、单位等，wetext）")
        num_conv_btn_0 = gr.Button("阿拉伯数字转汉字（直接）")
        single_char_btn = gr.Button("单字查询(查询输入文本的第一个字)")
        clear_btn = gr.Button("清空")

    # with gr.Row():
    seg_output = gr.Textbox(label="分词结果")
    pinyin_output = gr.Textbox(label="拼音转换结果")
    
    with gr.Row():
        auto_seg_btn = gr.Button("自动分词②")
        manual_seg_btn = gr.Button("手动分词(自己手动打空格)②")
        auto_translate_btn = gr.Button("翻译成口语（自动分词）")
        manual_translate_btn = gr.Button("翻译成口语（手动分词）")

    with gr.Row():
        ipa_btn = gr.Button("转国际音标③")
        pinyin_btn = gr.Button("拼音转换③")
    
    gr.Markdown("### 口音 / 拼音方案互转")
    gr.Markdown("填写汉字和对应的读音（空格分隔，每个字一个读音，多音字候选用 | 分隔），选择源与目标口音、源与目标拼音方案。"
                "只转拼音方案时可以不填汉字且口音保持一致。")
    with gr.Row():
        convert_han = gr.Textbox(label="汉字（口音互转需要）")
        convert_seq = gr.Textbox(label="读音")
    with gr.Row():
        from_accent = gr.Dropdown(choices=list(reversed_accent_dict.keys()), label="源口音", value="府城")
        to_accent = gr.Dropdown(choices=list(reversed_accent_dict.keys()), label="目标口音", value="府城")
        from_scheme = gr.Dropdown(choices=list(reversed_scheme_dict.keys()), label="源拼音方案", value=default_scheme_name)
        to_scheme = gr.Dropdown(choices=list(reversed_scheme_dict.keys()), label="目标拼音方案", value=default_scheme_name)
    convert_btn = gr.Button("互转")
    convert_output = gr.Textbox(label="互转结果")

    gr.Markdown("### 拼音反查")
    gr.Markdown("输入潮拼查字词：声调可省（写了就只查该声调）；**ee 表示 ê**（如 dieeziu = diê ziu）；可连续输入不加空格；"
                "nin / ni 两种写法都认。口音模糊按 accent.yaml 的各地口音读法匹配（如揭阳 geeg ion 查到「揭阳」）。")
    with gr.Row():
        lookup_text = gr.Textbox(label="拼音", placeholder="如 suantao、dieeziu、gêg ion5")
        lookup_coda = gr.Checkbox(label="韵尾模糊（-m/-ng、-b/-g）", value=True)
        lookup_accent = gr.Checkbox(label="口音模糊", value=True)
    lookup_btn = gr.Button("反查")
    lookup_output = gr.Markdown()

    # 按钮事件绑定
    auto_seg_btn.click(auto_segment, input_text, seg_output)
    manual_seg_btn.click(manual_segment, input_text, seg_output)
    auto_translate_btn.click(auto_translate, input_text, seg_output)
    manual_translate_btn.click(manual_translate, input_text, seg_output)

    num_conv_btn_0.click(number_conversion_0, input_text, seg_output)
    num_conv_btn_1.click(number_conversion_1, input_text, seg_output)

    single_char_btn.click(single_char_query, input_text, pinyin_output)
    clear_btn.click(clear_all, None, [input_text, seg_output, pinyin_output])
    ipa_btn.click(to_ipa, [seg_output, location, return_type, mode, nasal_style], pinyin_output)
    pinyin_btn.click(process_text, [seg_output, location, return_type, scheme, mode, nasal_style], pinyin_output)
    lookup_btn.click(pinyin_lookup, [lookup_text, lookup_coda, lookup_accent], lookup_output)
    lookup_text.submit(pinyin_lookup, [lookup_text, lookup_coda, lookup_accent], lookup_output)
    convert_btn.click(convert_between, [convert_han, convert_seq, from_accent, to_accent, from_scheme, to_scheme, nasal_style],
                      convert_output)

demo.launch()