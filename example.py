"""pypengim 用法示例。在仓库根目录运行：python example.py

模型模式（最后一段）需另装 onnxruntime、numpy，首次使用会自动下载模型。
"""
from pypengim import PyPengIm

pinyin_tool = PyPengIm()


# ======================================================================
# 一、注音
# ======================================================================
# 默认模式（规则：词典 + 分词）
print(pinyin_tool.pinyin('中心 企业'))
print(pinyin_tool.pinyin('方耀 翁万达'))

# 多音字模式：列出每个字的全部读音（含低频读音）
print(pinyin_tool.pinyin('家中', heteronym=True))

# 文本规范化：数字、日期、百分数、单位等按上下文读成汉字（wetext）
print('--- 文本规范化')
print(pinyin_tool.pinyin('2026年12月20日，涨了15%')['pinyin_seq'])
print(pinyin_tool.pinyin('2026年', normalize=False)['pinyin_seq'])   # 关闭规范化
print(PyPengIm(normalize=False).pinyin('3个')['pinyin_seq'])         # 实例默认关闭

# 鼻化韵写法：m/n/ng 声母后的元音默认写鼻化（nin5），可改为不带鼻化韵（ni5）
print('--- 鼻化韵写法')
print(pinyin_tool.pinyin('马年')['pinyin_seq'])                 # bhê2 nin5
print(pinyin_tool.pinyin('马年', nasal=False)['pinyin_seq'])    # bhê2 ni5
from pypengim.syllable import nasalize, denasalize
print(denasalize('muênh8'), nasalize('ni5'))                   # muêh8 nin5

# 返回结果对象 G2PResult：逐字对齐的 pairs()、pinyin_seq()、to_dict(scheme)
print('--- 结果对象')
result = pinyin_tool.convert('潮州食粿条', accent='ky')
print(result.pairs())          # [('潮', 'dio5'), ('州', 'ziu1'), ...]
print(result.pinyin_seq())     # dio5 ziu1 ziah8 guê2 diao5
print(result.to_dict('puj'))   # 与 pinyin(..., scheme='puj') 相同

# '#' 号控制词义：带 # 按潮汕话词义读
print(pinyin_tool.pinyin('生理')['pinyin_seq'])     # 普通话词义：生物体的有机活动
print(pinyin_tool.pinyin('生理#')['pinyin_seq'])    # 潮汕话词义：生意
print(pinyin_tool.pinyin('倚赖')['pinyin_seq'])     # 普通话词义：依赖
print(pinyin_tool.pinyin('倚赖#')['pinyin_seq'])    # 潮汕话词义：诬陷
print(pinyin_tool.pinyin('生理# 倚赖#')['pinyin_seq'])

# 字典里没有的字符原样输出
print(pinyin_tool.pinyin('*', accent='ky')['result'])


# ======================================================================
# 二、口音
# ======================================================================
print('--- 口音转换')
for accent in ['', 'hs', 'bh', 'ky', 'st', 'th', 'gz_c', 'gz_g', 'ap']:
    # tc 府城、hs 现代府城、bh 枫凤、ky 揭阳、st 汕头、th 澄海、gz_c/gz_g 金石、ap 庵埠
    print(accent or 'tc', pinyin_tool.pinyin('恁揭阳甜点', accent=accent)['pinyin_seq'])
print(pinyin_tool.pinyin('恁揭阳', accent='st')['result'])

# 只看规则给出的读音（不查特例表）
conv = pinyin_tool.accent_converter()
print(conv.apply_rules('ging1', 'ky'))     # gêng1（揭阳 ing -> êng）
print(conv.apply_rules('diam1', 'bh'))     # diêng1（枫凤没有闭口韵）

# 口音互转：任意口音 -> 任意口音。需要同时给出汉字和该口音下的读音（与汉字一一对应）
st = pinyin_tool.pinyin('冤家', accent='st', auto_split=False)['pinyin_seq']
print(pinyin_tool.convert_accent_between('冤家', st, 'st', 'ky'))   # 汕头 -> 揭阳
print(pinyin_tool.convert_accent_between('冤家', st, 'st', 'tc'))   # 汕头 -> 府城
# 只有单个音节、不知道汉字时是粗略转换（同一音节可能对应多个府城音节）
print(conv.convert_syllable('uang1', 'st', 'ky'))

# 查询单字的所有读音和各地口音
print(pinyin_tool.single_query('生'))


# ======================================================================
# 三、拼音方案、国际音标、音素
# ======================================================================
# 其它拼音方案：默认潮拼(pengim)；dieghv 潮语拼音、fielde 斐尔德、puj/pujn/pujs 白话字(符号/数字/上标声调)、
# ggn/ggns 家己人拼音(数字/上标声调)、chen 陈恩泉拼音
pinyin_seq = pinyin_tool.pinyin('我吃蘑菇中毒了')['pinyin_seq']
for scheme in ['dieghv', 'fielde', 'puj', 'pujn', 'pujs', 'ggn', 'ggns', 'chen']:
    print(scheme, pinyin_tool.pinyin('我吃蘑菇中毒了', scheme=scheme)['pinyin_seq'])
print(pinyin_tool.to_scheme(pinyin_seq, 'pujs'))

# 拼音方案互转：from_scheme 指定输入用的方案（默认潮拼），任意两个方案之间都能转
print(pinyin_tool.to_scheme('úa ngṳk mô', 'ggns', from_scheme='puj'))
print(pinyin_tool.to_scheme('ua2 jwg4 mo5', 'puj', from_scheme='chen'))

# 国际音标，以及反向转换 IPA -> 潮拼
print('--- 国际音标')
print(pinyin_tool.to_IPA(pinyin_seq))
print(pinyin_tool.from_IPA('ts ui ˥˧'))                            # zui2（空格可有可无）
print(pinyin_tool.from_IPA('tʰ iep ˥'))                            # tieb8（入声，˥ 按 8 调）
print(pinyin_tool.from_IPA(pinyin_tool.to_IPA(pinyin_tool.pinyin('潮州')['pinyin_seq'])))  # ['diê5', 'ziu1']

# 音素（声母 韵母+声调），便于 MFA 等工具训练
print(pinyin_tool.to_phoneme(pinyin_seq))


# ======================================================================
# 四、口语化
# ======================================================================
print('--- 口语化')
print(pinyin_tool.to_oral('你要去哪里玩', auto_split=True))
print(pinyin_tool.to_oral('我 要 去 做生意', auto_split=False))
print(pinyin_tool.to_oral('晚上 晚上1 晚上2 晚上3', auto_split=False))   # 加数字启用备选词


# ======================================================================
# 五、拼音反查（类似输入法）
# ======================================================================
print('--- 拼音反查')
r = pinyin_tool.lookup('suantao')                 # 可以不加空格连续输入
print([(c.text, c.pinyin) for c in r['words']])   # [('汕头', 'suan1 tao5')]
print([(s, [c.text for c in cs][:5]) for s, cs in r['chars']])
print(pinyin_tool.lookup('dieeziu')['words'][0].text)    # 潮州（ee 表示 ê）
print(pinyin_tool.lookup('geegion')['words'][0])         # 揭阳，按揭阳口音匹配
print(pinyin_tool.lookup('geegion', accent_fuzzy=False)['words'][:3])   # 关闭口音模糊后查不到“揭阳”
print(pinyin_tool.lookup('diang1')['chars'][0][1][:5])                  # 韵尾模糊：沾 diang1 -> 府城 diam1
print(pinyin_tool.lookup('diang1', fuzzy_coda=False, accent_fuzzy=False)['chars'][0][1][:5])  # 关闭后没有“沾”

# 潮拼合法性检查
print('--- 合法性检查')
print(pinyin_tool.is_valid_syllable('zui2'))            # True
print(pinyin_tool.check_syllable('ziu4'))               # (False, '非入声音节不能带 4、8 调')
print(pinyin_tool.check_syllable('big1'))               # (False, '入声音节只能带 4、8 调（或轻声 0）')
print(pinyin_tool.check_syllable('xua1'))               # x 先转 s：合法


# ======================================================================
# 六、谐音字转正字
# ======================================================================
print('--- 谐音字转正字')
print(pinyin_tool.to_standard('瓦唔北吕'))                  # 我唔𧧸你
print(pinyin_tool.to_standard('朋友矮，勒食饱未'))            # 朋友哙，你食饱未
print(pinyin_tool.to_standard('鸡市'))                     # 街市
print(pinyin_tool.homophone_lookup('矮'))                   # 矮 -> 哙（啊）、会
print(pinyin_tool.pinyin('瓦黄北吕', homophone=True)['pinyin_seq'])   # 先转正字再注音：ua2 m6 bag4 le2
from pypengim.homophone import HomophoneConverter
print(HomophoneConverter().convert('扑母'))        # 肏母 


# ======================================================================
# 七、数字（旧接口）
# ======================================================================
from pypengim.utils import num_to_chinese, num_to_chinese_smart

print(num_to_chinese('15'))          # 【一 幺】五
print(num_to_chinese('120'))         # 【一 幺】二零
print(num_to_chinese_smart('15'))    # 十五（TextNormalizer.normalize 的简写）
print(num_to_chinese_smart('120'))   # 一百二十


# ======================================================================
# 八、模型模式（g2pW，需 pip install ".[model]"；首次使用自动下载模型）
# ======================================================================
try:
    model_tool = PyPengIm(mode='model')
    print('--- 模型模式')
    print(model_tool.pinyin('我在潮汕食粿条。')['pinyin_seq'])
    print(model_tool.pinyin('恁揭阳', accent='ky')['result'])        # 口音转换、拼音方案等用法与规则模式相同
    print(pinyin_tool.pinyin('陈氏大宗祠在许厝山', mode='model')['pinyin_seq'])  # 也可以按次切换模式
except ImportError as e:
    print(e)
