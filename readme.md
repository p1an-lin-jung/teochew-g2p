### 潮州话文本处理工具（pyPengIm）介绍

本项目是潮汕话语音合成（text-to-speech，TTS）的铺垫工作，用于潮汕话的文本端处理。在语音合成中，通常分成文本前端、声学模型、声码器三个模块，而对于中文类的语音合成，文本前端（特别是汉字-拼音转换模块）对语音合成的结果影响巨大。目前，由于（~~砖家叫兽们不干人事~~）潮汕话的网络资料极少，基本为民间爱好者自建网站，而缺乏较为权威的机构或高校整理和发布，因此，潮汕话的正字法、汉字-拼音转换模块、拼音到音素转换、区域口音转换工具、拼音转国际音标工具等等，均是一片空白。

为了解决当前研究的空白，本项目基于1960年的潮汕话拼音方案，以及 [潮州音字典](http://www.czyzd.com/)、[潮州母语网（潮典）](https://www.mogher.com/baike)、[learn teochew](https://learnteochew.com/)提供的资料，构建起一个文本处理工具，支持以下功能：

- 1、支持从汉字输入，并输出对应的潮汕话拼音，可以输出常用高频的读音，也可输出所有的读音。

- 2、支持分词功能和多音字消歧功能。

- 3、默认以潮州市区的府城音为标准，并支持将府城音转换到汕头市区音、揭阳市区音、澄海口音等，后续将尝试支持更多口音，如饶平、汕头市郊音等口音。

- 4、支持将普通话的词汇，翻译为更地道的潮汕话口语表达。

- 5、支持将潮拼转为国际音标。

- 6、支持GUI操作。 

- **7、在线UI-demo:[huggingface](https://huggingface.co/spaces/panlr/teochew_pyPengIm)|[modelscope](https://www.modelscope.cn/studios/zzhway/teochew_pyPengIm/)**



### 最近更新
更新记录见 [CHANGELOG.md](./CHANGELOG.md)。

### 使用方法/示例

#### 0、安装
```
pip install .          # 在仓库根目录执行；开发时可用 pip install -e .
```
依赖：jieba、pyyaml、wetext（文本规范化）。词典数据随包安装，不需要在仓库根目录下运行。
使用模型模式另需 onnxruntime、numpy：`pip install ".[model]"`。


#### 1、模型模式（g2pW），批量调用时，推荐使用
除了原有的规则模式（词典 + jieba 分词消歧），还可以使用基于 [g2pW](https://github.com/GitYCC/g2pW) 架构训练的潮州话多音字消歧模型 [panlr/teochew_g2pW_onnx](https://huggingface.co/panlr/teochew_g2pW_onnx)（TinyBERT 底座，ONNX 约 60MB）。模型按整句上下文判断多音字读音，默认输出府城音、默认只输出一个预测读音，与规则模式一致。

模型模式能处理许多复杂情况（如姓氏、人名、地名、传记、堂号等）。

安装依赖：
```
pip install ".[model]"     # 或 pip install onnxruntime numpy
```

使用：
```
from pypengim import pyPengIm

tool = pyPengIm(mode='model')        # 首次使用会自动下载模型
print(tool.pinyin('我在潮汕食粿条。')['pinyin_seq'])
# ua2 do6 diê5 suan1 ziah8 guê2 diou5 ， ain3 ziah8 gang1 hu1 dê5 。

tool.pinyin('恁揭阳', accent='ky')                # 口音转换、拼音方案、IPA 等用法与规则模式相同
tool.pinyin('陈氏大宗祠在许厝山', mode='rule')     # 单次调用可用 mode 参数切换模式

rule_tool = pyPengIm()                          # 默认仍是规则模式，不加载模型
rule_tool.pinyin('潮州', mode='model')           # 需要时再按次加载模型
```

- **自动下载**：模型默认保存在 `~/.cache/pypengim/teochew_g2pW_onnx`，可以用 `pyPengIm(mode='model', model_dir=...)` 或环境变量 `PYPENGIM_MODEL_DIR` 修改。下载时先访问 huggingface.co，访问不了会自动改用镜像 [hf-mirror.com](https://hf-mirror.com)；设置了 `HF_ENDPOINT` 环境变量时优先使用它。`auto_download=False` 可关闭自动下载。
- 也可以提前手动下载：`python -m pypengim.g2pw download [--dir 目录] [--endpoint https://hf-mirror.com]`。
- 输出格式与规则模式完全相同。分词结果仍用来组织 `result` 和做词级口音转换（如揭阳「家己」），但每个字的读音由模型按整句给出。
- 带 `#` 的词（潮汕话词义），如果在潮汕话词表里有，就按词表读；模型给不出读音的字回退到字典；字典也没有的字输出 `None`。
- 模型还能读阿拉伯数字和英文字母（如 `QQ` → `kiu1 kiu1`），规则模式下这些字符原样输出。
- `heteronym=True`（多音字模式）在两种模式下一样，都列出字典里的所有读音。
- 单独调用模型：`from pypengim.g2pw import TeochewG2PW; TeochewG2PW()('潮州音乐')` 返回逐字读音列表（标点为 `None`）。
- GUI 里新增了“转换模式”下拉框，可以选“规则”或“模型”。

#### 2、默认模式（规则模式），当需要手动决策时使用

模型模式虽然比较方便，但是有很多情况下，还是需要手动决策，因为不少词汇在潮语中存在多种兼容的正确读音（如开、安、放等字），而模型只能给出一种。


使用方法：声明实例，调用类函数，默认是优化模式（以府城音为标准），并自动用jieba库分词，输出最优匹配的读音。

```
from pypengim import pyPengIm

pinyin_tool = pyPengIm()
print(pinyin_tool.pinyin('中心 企业'))

输出：
{'result': [['中心', ['dong1'], ['sim1']], ['企业', ['gi6'], ['ngiab8']]], 'pinyin_seq': 'dong1 sim1 gi6 ngiab8', 'surname_notice': []}

print(pinyin_tool.pinyin('方耀 翁万达')) 

输出：
{'result': [['方耀', ['bung1'], ['iou6']], ['翁万达', ['êng1'], ['bhuêng7'], ['dag8']]], 'pinyin_seq': 'bung1 iou6 êng1 bhuêng7 dag8', 'surname_notice': [['方', ['bung1']], ['翁', ['êng1']]]}
```

默认情况下，.pinyin()接口会返回一个字典，包含三个key：
```
'result'：对应的内容是一个列表，列表的每一个item都代表一个【分词-拼音对】，类型也是列表，
item的第一个元素是当前的【分词】，若分词有n个字，那么接下来就会有n个元素，每一个元素代表第i个字的读音列表。

在默认的情况下，会自动根据分词进行多音字消歧，上述例子中的【中】、【企】都是多音字，通过词典的规则匹配锁定正确读音。

'pinyin_seq'：由于'result'的层次结果稍复杂，所以提供直接的拼音序列。

'surname_notice'： 潮汕话中的姓氏读音较为特殊且复杂，规则模式下，工具🈚️法智能化判断一个词是否应该用特有的姓氏异读，所以输出surname_notice作为提示。
上述例子中的【方】、【翁】都是姓氏，需要采用专门的姓氏读法。

```

#### 3、 多音字模式 
设置`heteronym=True`，启用多音字模式。输出每一个字符的所有潜在读音，带星号（*）表示该音较为低频，或者只存在于少数特定词汇，如【家己】、【目的】等。

```
pinyin_tool.pinyin('家中',heteronym=True)

输出：
{'result': [['家', ['gê1', 'gia1*', 'ga1*', 'kia1*']], ['中', ['dong1', 'dang1', 'dong3', 'dêng3']]], 'pinyin_seq': 'gê1|gia1|ga1|kia1 dong1|dang1|dong3|dêng3', 'surname_notice': []}
```
上述例子中，【家】字有4个读音，但只有【gê1】是较常用的，【ga1】只用于【家己】，【gia1】用于古文、古诗词，【kia1】用于方言词汇【私@sai1 家@kia1】、【私家钱】等，表示私人的、私房的（但似乎现在也较少用这词）。

而【中】字也同样也4个读音，在普通话里有 zhōng、zhòng 两个读音，两个读音分别有文读、白读，所以在潮汕话里就有4个读音，其中，【zhōng】对应【'dang1'（白），'dong1'（文）】，【zhòng】对应【'dong3'（文）, 'dêng3'（白）】。


#### 4、口音转换
默认情况下，输出府城音(tc)，通过`accent`参数，可以转为汕头（st）、澄海（th）、揭阳（ky）三种口音
```
pinyin_tool.pinyin('恁揭阳')['result'] # 潮州府城口音
pinyin_tool.pinyin('恁揭阳',accent='st')['result'] # 转汕头口音
pinyin_tool.pinyin('恁揭阳',accent='th')['result'] # 转澄海口音
pinyin_tool.pinyin('恁揭阳',accent='ky')['result'] # 转揭阳口音

分别输出：
[['恁', ['ning2']], ['揭阳', ['gig4'], ['iên5']]]
[['恁', ['ning2']], ['揭阳', ['gig4'], ['ion5']]]
[['恁', ['neng2']], ['揭阳', ['gig4'], ['iên5']]]
[['恁', ['nêng2']], ['揭阳', ['gêg4'], ['ion5']]]

```
#### 5、 分词方式
中文语境特殊，不同的分词情况，可能会导致不同的读音。通过`auto_split`提供两种分词模式：

- 5.1 jieba自动分词，借助jieba工具分词并替换

- 5.2 手动打空格分词，在jieba工具不智能的情况下使用，并且可以获取选取备选词，方便下一步做口语化转换。样例见6、


#### 6、口语转化
为了让潮汕话文本更贴近真实口语，可以通过`.to_oral`实现口语转化，将部分词汇替换为潮州方言词。转换之后，再通过上述的`.pinyin`接口转换为拼音。带'#'的词汇表示发声转换的词汇，采用本地方言读法。

```

oral_text=pinyin_tool.to_oral('你要去哪里玩',auto_split=True)# 自动分词
print(oral_text)
# pinyin_tool.pinyin(oral_text) ## 转拼音

oral_text=pinyin_tool.to_oral('我 要 去 做生意',auto_split=False)# 自动分词不准，手动打空格分词。
print(oral_text)

输出：
你 欲# 去 底块# 𨑨迌#
我 欲# 去 做生理#
```
- 备选词模式
  部分普通话词汇会对应多个潮汕话词汇，或者该普通话词汇不一定非要转，这部分词汇我在 [映射词典](./pypengim/data/word_dict/mandarin_to_teochew.txt)中，采用加数字1、2、3、4的方式控制转换。
  ```
    print(pinyin_tool.to_oral('晚上 晚上1 晚上2 晚上3',auto_split=False))# 加数字1、2、3，启用备选词

    输出：
    暝囝# 夜旰# 一夜# 夜昏囝#
  ```


- '#'控制是否启用本地词汇模式，因为有部分词汇分别可以作为本地词和普通话词汇，在两种情况下读音不同。
  ```
    print(pinyin_tool.pinyin('生理')['pinyin_seq'])# 作为普通话词义，表示生物体的有机活动
    print(pinyin_tool.pinyin('生理#')['pinyin_seq'])# 只作为潮汕话词义，表示生意 
    
    输出:
        sên1 li2
        sêng1 li2

    print(pinyin_tool.pinyin('倚赖')['pinyin_seq'])# 普通话词义，表示依赖、依靠
    print(pinyin_tool.pinyin('倚赖#')['pinyin_seq'])# 潮汕话词义，表示诬陷、诬赖 

    输出:
      i2|in2 nai6
      ua2 lua7

  ```

#### 7、单字模式
查询单个字的所有读音和所有口音
```
print(pinyin_tool.single_query('生'))

{'潮州': ['生', ['sên1', 'cên1', 'sêng1']], '汕头': ['生', ['sên1', 'cên1', 'sêng1']], '澄海': ['生', ['sên1', 'cên1', 'sêng1']], '揭阳': ['生', ['sên1', 'cên1', 'sêng1']]}

```

#### 7.1、鼻化韵写法（默认）与不带鼻化韵写法
m、n、ng 声母后的元音，实际发音都带鼻化。本工具默认采用**鼻化韵写法**：元音收尾的韵母末尾加 `-n`，以 `-h` 收尾的在 `h` 前加 `-n`（`-nh`），如 `ni5` 写作 `nin5`、`mê2` 写作 `mên2`、`muêh8` 写作 `muênh8`。以辅音收尾的韵母（`-ng`、`-m`、`-b`、`-g`、`-d`）和成音节鼻音不受影响。

**默认用鼻化韵**：做 TTS（以及 MFA 对齐等）时，常常把音节拆成“声母 + 韵母”来建模。如果写成 `ni5`，拆出来的韵母 `i` 就和 `di5`、`zi5` 里的口元音 `i` 混在一起；写成 `nin5` 后，韵母是鼻化的 `in`，与实际发音、与国际音标里的 `ĩ` 都能对上，声学模型更准确。

如果更习惯传统的写法，可以用 `nasal=False` 输出不带鼻化韵的写法。两种写法一一对应，可以无损互转：
```
pinyin_tool.pinyin('马年')['pinyin_seq']                  # bhê2 nin5（默认：鼻化韵）
pinyin_tool.pinyin('马年', nasal=False)['pinyin_seq']     # bhê2 ni5（不带鼻化韵）

pyPengIm(nasal=False)                                     # 也可以设为实例默认值

from pypengim.syllable import nasalize, denasalize
denasalize('muênh8')   # muêh8
nasalize('ni5')        # nin5
```
- `result`、`pinyin_seq`、`surname_notice` 都按所选写法输出；`convert_accent_between` 输入可以是任意一种写法，输出同样由 `nasal` 参数决定。
- GUI 里新增了“m/n/ng 后的写法”下拉框。


#### 8、其它拼音方案
默认输出潮拼（Pêng'im）。通过 `scheme` 参数，可以把结果直接输出成其它方案；也可以用 `to_scheme` 转换已有的潮拼序列。

| scheme | 方案 | 示例（`水` zui2） |
|---|---|---|
| `pengim` | 潮拼（默认） | `zui2` |
| `dieghv` | 潮语拼音 | `zui2`（ṳ 写作 v，如 `e`→`v`） |
| `fielde` | 斐尔德拼音（附加符号声调） | `cúi` |
| `puj` | 白话字，变音符号声调 | `tsúi` |
| `pujn` | 白话字，数字声调 | `tsui2` |
| `pujs` | 白话字，上标数字声调 | `tsui²` |
| `ggn` / `ggns` | 家己人拼音（Gaginang Peng'im），数字 / 上标声调 | `jui2` / `jui²` |
| `chen` | 陈恩泉《潮语拼音方案》 | `zui2` |

```
print(pinyin_tool.pinyin('我吃蘑菇中毒了', scheme='puj')['pinyin_seq'])
输出：úa ngṳk mô kou tong ta̍k liòu

print(pinyin_tool.pinyin('我吃蘑菇中毒了', scheme='chen')['pinyin_seq'])
输出：ua2 jwg4 mo5 gou1 doj1 dak8 liou3

# 已有潮拼序列时
print(pinyin_tool.to_scheme('ua2 ng eg4', 'ggns'))
```

说明：
- `result` 字段始终是潮拼，只有 `pinyin_seq` 会按 `scheme` 转换，因此可以和口音转换（`accent`）一起使用。
- 各方案的声母、韵母对应表放在 `pypengim/data/romanization/`（`puj.txt`、`fielde.txt`、`dieghv.txt`、`ggn.txt`、`chen_enquan.txt`），格式同 `pypengim/data/phonology/syllable_to_ipa.txt`，可以自行修改。
- 白话字、斐尔德、潮语拼音、家己人的对应关系整理自 [pengim-js](https://github.com/learn-teochew/pengim-js)（MIT）；其中斐尔德词典原本没有的府城/金石韵母（如 `eng`、`iêng`、`ung`）按白话字韵母类推。
- 陈恩泉拼音依据 `chen_enquan_ipa.txt` 中的拼音与国际音标对照，与本项目 IPA 逐个对齐：100 个韵母里 83 个与原表国际音标完全一致，另外 17 个（`iêng`、`iou`、`êi` 等府城音特有的韵母，以及金石韵）按其拼写规则类推。
- 金石韵 `er`、`erh`、`ern`（[ɤ]）在各原方案里都没有写法，本仓库自定：白话字写 `or`、`orh`、`orⁿ`，其它方案写 `er`、`erh`、`ern`。
- 前鼻音（舌尖韵尾 [n]/[t̚]）：潮汕三市市区在内的多数地区已并入舌根韵尾 [ŋ]/[k̚]，少数地区仍有保留。潮拼里 `-n` 已用来记鼻化韵，所以把这一对韵尾记为 `-nd`/`-d`；白话字写 `-n`/`-t`。目前收录 14 个韵母：`and ad iênd iêd ind id und ud end ed uênd uêd uand uad`，如 `zind1`→`tsin1`、`zad4`→`tsat4`。词典本身还没有标注这些读音，其它方案和国际音标暂未收录。
- 陈恩泉方案是揭阳音，成音节鼻音 `ng`、`ngh`、`hng`、`hngh` 按原文写作 `wn`、`wq`、`hwn`、`hwq`。
- 拼音方案可以互转：`to_scheme(序列, 目标方案, from_scheme=源方案)`，源方案默认是潮拼。内部先还原成潮拼再转目标方案，所以任意两个方案之间都能转，无法识别的音节原样保留。
- 反向解析的限制：斐尔德把 5 调与 8 调都写成 `^`，靠入声韵尾区分；陈恩泉里 `en` 与 `ng` 都写成 `wn`，反向一律取 `ng`（词典里没有 `-en` 韵母）。词典里全部 2700 多个音节在各方案里往返都能还原。


#### 9、口音互转
口音转换（`pypengim/data/accent_convert/` 下的规则和特例表）只描述“府城 → 其它口音”，现在支持任意口音之间互转：先把源口音的读音还原成府城音节，再转到目标口音。口音代码：`tc` 府城、`hs` 现代府城、`bh` 枫凤、`ky` 揭阳、`st` 汕头、`th` 澄海、`gz_c` / `gz_g` 金石、`ap` 庵埠。

- 现代府城（`hs`）：元音高化，iam → iem、iab → ieb、iou → ieu，如 甜 diem5、小 sieu2。
- 枫凤（`bh`）：与府城基本相同，但没有闭口韵，iam → iêng、iab → iêg，如 甜 diêng5。

### 口音代码表格
|口音代码|口音名称|适用地区/场景|
|--|--|--|
| tc | 府城 | 比较理想的标准府城音|
| hs | 现代府城| 发生了元音高化；适用于潮州老城区、古巷、登塘、文祠、归湖、意溪、赤凤等地 |
| bh | 枫凤 | 适用于 湘桥区非古城区域、枫溪、凤塘、浮洋北部、江东北部、官塘、磷溪等地|
| ky | 揭阳 | 揭东、榕城、潮阳的关埠金灶等地|
| st | 汕头 | 市区音，其他的鮀浦、外砂-新溪、鸥汀-岐山等地有差异|
| th | 澄海 | 主要面向澄海城区，其他地区（莲阳、东里、溪南、坝头、盐鸿等）有差异|
| gz_c | 金石-经典 | 金石、沙溪、龙湖的一些村落|
| gz_g | 金石-泛 | 金石、沙溪、龙湖、彩塘|
| ap | 庵埠 | 庵埠镇，内部有差异|

```
st = pinyin_tool.pinyin('冤家', accent='st', auto_split=False)['pinyin_seq']   # uang1 gê1（汕头）
print(pinyin_tool.convert_accent_between('冤家', st, 'st', 'ky'))              # uang1 gê1（揭阳）
print(pinyin_tool.convert_accent_between('冤家', st, 'st', 'tc'))              # uêng1 gê1（府城）
```

有些读音只在特定词里才变，如「家己」（自己）在揭阳读 `ga1 di7|li7`，但「己」单用时不变。这类情况写成词级映射，见【14、自定义口音】：

```
pinyin_tool.pinyin('我家己去', accent='ky')['pinyin_seq']                  # ua2 ga1 di7|li7 ke3
pinyin_tool.pinyin('己', accent='ky')['pinyin_seq']                        # gi2（不变）
print(pinyin_tool.convert_accent_between('家己', 'ga1 di7', 'ky', 'st'))  # ga1 gi7
```

- 读音要和汉字一一对应，数量对不上会抛出 `ValueError`；字不在词典里、读音不属于该字时，原样保留不报错。
- GUI 里新增了“口音 / 拼音方案互转”区域，可以同时选源 / 目标口音和源 / 目标拼音方案。

#### 10、转国际音标（IPA）
输入潮州拼音序列，输出IPA序列（列表格式），其中，每一个item的声母、韵母、声调用空格风格
```
pinyin_seq=pinyin_tool.pinyin('我吃蘑菇中毒了')['pinyin_seq']
print(pinyin_tool.to_IPA(pinyin_seq))

输出：['ua ˥˧', 'ŋ ɯk ˨', 'm o ˥', 'k ou ˧', 't oŋ ˨˩˧', 't ak ˥', 'l iou ˨˩˧'] 
```

反向转换（国际音标 → 潮拼）：`from_IPA` 接受单音节字符串（空格可有可无）或 `to_IPA` 返回的列表。音标里的 `˥` 兼作 5 调和入声 8 调，按韵尾是否入声区分；无法识别的返回 `None`。
```
pinyin_tool.from_IPA('ts ui ˥˧')                 # 'zui2'
pinyin_tool.from_IPA('tsui˥˧')                   # 'zui2'
pinyin_tool.from_IPA('tʰ iep ˥')                 # 'tieb8'（入声，˥ 按 8 调）
pinyin_tool.from_IPA('ŋ ˥')                      # 'ng5'（自成音节鼻音，按 5 调）
pinyin_tool.from_IPA(pinyin_tool.to_IPA(pinyin_tool.pinyin('潮州')['pinyin_seq']))  # ['diê5', 'ziu1']
```


#### 11、音素模式
输出更小的音素单元（【声母 韵母+声调】），主要是便于MFA（Montreal Forced Aligner）等工具的训练

```
pinyin_seq=pinyin_tool.pinyin('我吃蘑菇中毒了')['pinyin_seq']
print(pinyin_tool.to_phoneme(pinyin_seq))

输出：['ua2', 'ng eg4', 'm o5', 'g ou1', 'd ong3', 'd ag8', 'l iou3']
```

#### 12、文本规范化（数字、日期、单位等）
注音前会自动做文本规范化（基于 [wetext](https://github.com/pengzhendong/wetext)，即 WeTextProcessing 的 WFST 规则），按上下文决定数字的读法：年份、电话号码逐字读（1 读“幺”），数值、日期、百分数、温度、单位等按数值读。
```
pinyin_tool.pinyin('2026年12月20日')['pinyin_seq']   # 规范化成“二零二六年十二月二十日”再注音
pinyin_tool.pinyin('2026年', normalize=False)       # 关闭规范化：数字原样输出
PyPengIm(normalize=False)                           # 也可以设为实例默认值

from pypengim.normalizer import TextNormalizer
n = TextNormalizer()
n.normalize('价格是12.5元，涨了15%')      # 价格是十二点五元，涨了百分之十五
n.normalize('我的电话是13812345678')      # 我的电话是幺三八幺二三四五六七八
n.normalize('今天气温-3.5℃，体重60kg')    # 今天气温负三点五摄氏度，体重六十千克
```
- 空格（手动分词）和 `#`（潮汕话词义）会原样保留，规范化按空格分段进行。
- 没有上下文的纯数字读法有歧义，如单独的 `120` 会被当作号码读成“幺二零”，`120个` 才读“一百二十个”。拿不准时请手动改写，或关掉规范化。
- 旧函数仍可用：`utils.num_to_chinese('15')` 逐字转换（【一 幺】五）；`utils.num_to_chinese_smart(text)` 现在等同于 `TextNormalizer().normalize(text)`（原先用 cn2an，已移除该依赖）。

#### 13、字典中不包含的汉字或字符，输出'None'字符。
```
print(pinyin_tool.pinyin('*',accent='ky')['result']) # 转揭阳口音
[['*', ['None']]]
```

#### 14、自定义口音
口音转换分两层：**总体规则 + 特例表**（特例优先级更高）。在 `pypengim/data/accent_convert/accent.yaml` 里增加一项：
```accent.yaml
new_accent:
  path: to_new_accent.txt      # 特例表，可省略
  name: "新口音"
  rules:
    finals:                    # 总体规则：府城韵母 -> 目标韵母，声母、声调不变
      ing: êng
      ig: êg
      iab: iag
      am: ang                  # 如无闭口韵
      hng: hêng                # 成音节鼻音整体替换
    conditional:               # 条件规则：限定声母（及声调），优先于总体规则
      - initials: [b]
        tones: [8]
        finals: {ig: iag}      # 毕 big8 -> biag8
      - initials: [m]
        finals: {ong: oun}     # 某 mong2 -> moun2
```

特例表 `to_new_accent.txt` 只写不符合规则的字、词，格式为 `{字}_{府城音}#{目标口音}`，注释行以 `%` 开头。例如揭阳的规则转换会把「宾」转成 bêng1，实际读 biang1，就用特例表覆盖；「看/睇」按照规则转成 tain2， 但实际应该保持府城读音，就写成目标音与府城音相同：
```
宾_bing1#biang1
看_toin2#toin2
```

除了字对字，也支持词对词：`{词}_{府城读音}#{目标读音}`，读音按字用空格分隔，每个字的多个候选用 `|` 分隔。
只有整个词出现（可以在更长的分词结果里，如「家己人」）、且府城读音对得上时才生效，其它情况仍按字转换：
```
家己_ga1 gi7#ga1 di7|li7
```

转换优先级：词级特例 > 字级特例 > 条件规则 > 总体规则 > 与府城相同。现有各口音的规则可直接参考 `accent.yaml`。
只想看规则给出的读音（不查特例表）：`pinyin_tool.accent_converter().apply_rules('ging1', 'ky')` → `gêng1`。



#### 15、拼音反查（类似输入法）
输入潮拼，查出对应的字和词。可以不加空格连续输入：
```
r = pinyin_tool.lookup('suantao')
[(c.text, c.pinyin) for c in r['words']]         # [('汕头', 'suan1 tao5')]
[(s, [c.text for c in cs][:5]) for s, cs in r['chars']]
# [('suan', ['霰', '山', '汕', '产', '浐']), ('tao', ['叨', '淘', '匋', '陶', '夲'])]

pinyin_tool.lookup('dieeziu')['words'][0].text   # 潮州（ee 表示 ê）
pinyin_tool.lookup('geegion')['words'][0]        # 揭阳 gig4 iên5，匹配方式：口音写法（揭阳）
```
规则：
- **声调可省**：`ziu` 匹配所有声调；写了声调（`ziu1`）就只匹配该声调。
- **`ee` 表示 `ê`**：键盘上不好打 ê，可以写成 ee，如 `deeng` = dêng。
- **鼻化韵两种写法都兼容**：`ni` 与 `nin` 等价（m / n / ng 声母后）。
- **口音模糊**：按 `accent.yaml` 的规则和特例，把每个字的府城音转成各地口音，作为额外写法。例如揭阳人写 `gêg ion` 也能查到「揭阳」（府城 gig4 iên5）。可用 `accent_fuzzy=False` 关闭。
- **韵尾模糊**：-m 与 -ng、-b 与 -g（以及 -nd/-d 与 -ng/-g）不区分。可用 `fuzzy_coda=False` 关闭。
- 排序：完全匹配 > 口音写法匹配 > 韵尾模糊；同等匹配时主字表 > 扩展字表 > 低频读音。
- 返回 `{'segments': 切分, 'words': 候选词, 'chars': [(音节, 候选字), ...]}`，候选项有 `text`、`pinyin`（府城读音）、`match_name`（匹配方式）。
- 反查器也可单独使用：`pinyin_tool.pinyin_lookup()` 返回 `pypengim.lookup.PinyinLookup`。
- GUI 里新增了“拼音反查”区域。

- **兼容不懂的用户**：`x` 会先转成 `s`（如 `xuan` 等同 `suan`）。
- 输入的音节会做合法性检查（见 15.1），不合法的音节（如 `ziu4`、`fuh4`）不会匹配。

#### 15.1、潮拼合法性检查
音节 =（声母）+ 韵母 + 声调。`pypengim.validity` 检查一个写法是否是合法的潮拼音节：
```
from pypengim.validity import check, is_valid
is_valid('zui2')       # True
check('ziu4')          # (False, '非入声音节不能带 4、8 调')
check('big1')          # (False, '入声音节只能带 4、8 调（或轻声 0）')
check('ja1')           # (False, '声母 j 不在方案内（可用声母：…）')
check('zzz1')          # (False, '韵母 zz 不在方案范围内')

pinyin_tool.is_valid_syllable('zui2')    # True
pinyin_tool.check_syllable('ziu4')       # (False, '非入声音节不能带 4、8 调')
```
规则：
- **声母**（18 个）：b、p、bh、m、d、t、n、l、z、c、s、r、g、k、gh、ng、h，允许零声母。f、j、q、v、w、y 不在方案内（输入时 `x` 先转成 `s`）。
- **韵母**：须在 `pypengim.syllable` 的 `FINALS`（元音韵、鼻韵、鼻化韵、入声韵等）或 `NASALS`（自成音节鼻音 m、ng、hm、hng 等）之内。
- **声调**：0–8，0 为轻声，任何音节都可以用。
  - 入声（`-h`、`-b`、`-g` 收尾，`-ng` 不算；自成音节 `ngh`、`hngh` 也算入声）只能带 4、8 调；
  - 其余舒声、鼻化韵、自成音节鼻音只能带 1、2、3、5、6、7 调。

#### 16、谐音字转正字
潮汕人在微信、抖音等平台常把字写成同音或近音的谐音字（如 瓦=我、吕=你、爱=欲）。对照表在 `pypengim/data/word_dict/homophone_substitution.txt`，每行 `谐音字#正字#拼音#普通话释义`。
```
pinyin_tool.to_standard('瓦黄北吕')                 # '我唔𧧸你'
pinyin_tool.to_standard('朋友矮，勒食饱未')           # '朋友哙，你食饱未'
pinyin_tool.to_standard('鸡市')                     # '街市'
pinyin_tool.homophone_lookup('矮')                  # 矮 → 哙（啊）、会，含拼音和释义
pinyin_tool.pinyin('瓦黄北吕', homophone=True)['pinyin_seq']   # 'ua2 m6 bag4 le2'（先转正字再注音）

from pypengim.homophone import HomophoneConverter
conv = HomophoneConverter()
conv.convert('瓦莫吕')                              # '我孬你'
conv.lookup('吕')[0].to_dict()                      # {'word': '吕', 'standard': '你', 'pinyin': 'le2', ...}
```
- 转换时最长优先，只取首选正字；谐音字和正字相同的（如 无、落雨）不变。
- 拉丁谐音字不分大小写，前后不紧挨字母才匹配（`for` 不会匹配 `before` 里的 for）。
- `homophone=True` 会把文本里的谐音字一律换成正字。不少谐音字本身也是常用字（爱、无、地、公、以……），普通文本不要打开。
- GUI 第 2 步有“谐音字转正字”按钮。

### 代码结构
```
pypengim/
├── core.py        PyPengIm 门面类：串起下面各组件，提供 pinyin() / convert() / lookup() 等接口
├── normalizer.py  TextNormalizer：文本规范化（wetext）
├── segmenter.py   Segmenter：分词（独立的 jieba 实例 + 本项目用户词典）
├── predictor.py   读音预测策略：RulePredictor（词典）、ModelPredictor（g2pW）、HeteronymPredictor（全部读音）
├── result.py      WordToken / G2PResult：注音结果对象（pinyin_seq()、pairs()、to_dict()）
├── lexicon.py     LexiconStore：字表、词表的统一加载与缓存，各组件共用
├── accent.py      AccentConverter：口音转换（规则 + 特例）与口音互转
├── lookup.py      PinyinLookup：拼音反查
├── homophone.py   HomophoneConverter：网络谐音字 -> 正字
├── syllable.py    Syllable 值对象：音节拆分、鼻化韵写法；声母韵母表
├── romanization.py 拼音方案互转
├── g2pw.py        g2pW 模型（ONNX）的下载与推理
├── ipa.py         IPA -> 潮拼反向转换
└── utils.py       零散工具函数
```
注音流程：规范化 → 分词 → 读音预测 → 口音转换 → 鼻化韵写法 → `G2PResult`。各组件都可以单独使用，例如：
```
from pypengim import PyPengIm
tool = PyPengIm()
result = tool.convert('潮州食粿条', accent='ky')   # G2PResult
result.pairs()          # [('潮', 'dio5'), ('州', 'ziu1'), ...]
result.pinyin_seq()     # 'dio5 ziu1 ziah8 guê2 diao5'
result.to_dict('puj')   # 与 pinyin(..., scheme='puj') 相同
```

### 图形界面版本
以交互方式调整分词、口音、拼音方案、转换模式、文本规范化和拼音标注，并支持拼音反查。改为html，去除 Gradio。

输入文本后点“一键注音”（或 Ctrl/⌘ + Enter）直接出结果；中间每一步（规范化、分词、口语化）的结果都会显示出来，需要时改好再点“拼音转换”。结果框右上角可一键复制。

```
运行：
python gui_server.py          # 可加端口号，默认 7860

浏览器打开：
http://127.0.0.1:7860
```

![界面](./image/gui.jpg)


### [潮州话拼音方案](http://www.czyzd.com/data/chaopin)和标准音
目前，在各种潮汕话的文字或网络资料中，最通用的是广东省教育部门于1960年9月公布的潮州话拼音方案（Pêng'im），该方案以汕头市的口音为基础，以拉丁字母拼写语音，声调标数字显示，总共包括了17个声母（不计零声母）、59个韵母、8个基础声调。

但事实上，该方案不收录有音无字或例字甚少的韵母，如aon （好）、uên（横）、uin（畏）、oun（虎）、iun（幼）、uain（县）、aoh（乐）和eg（乞）等；也不收录其他地区特有的韵母，如潮州市区的iêng（焉）、uêng（冤）、iêg（噎）和uêg（越）等韵母。若考虑这部分未收录的韵母，潮汕话的韵母超过80个。

此外，潮汕话的声调也不止8个。在连读时，潮汕话存在非常复杂的变调情况，有些音调经过变调之后，变成8个基础调之外的衍生调。若考虑衍生调以及不同地区的不同情况，潮汕话总共有10多个声调，一般来说，潮州、揭阳最多有12个声调个。

南方方言普遍十里不同音，潮汕话作为一门以口头交流为主的方言，自然也有着多种多样的口音种类，往大了分，通常按照河流分成韩江音、榕江音、练江音和黄冈河音。往细了分，光是汕头市区（金平、龙湖），也可分成四五种口音。要在文本端处理，就需要指定其一为标准。本项目遵循【潮州音字典】，以潮州的府城音为标准。


#### 为什么以府城音为标准音？
潮州府城音主要分布以潮州府城、北关、意溪、归湖、文祠等地，具有明显的闭口韵、伪前鼻音（iêng、uêng），是韵母数量最多的一种口音之一，相比于其他口音，对汉字的读音具有较高的区分度，而且从19世纪传教士留下的文献，一直到新中国成立后的方言研究，府城音的记录和研究一直是最为充分的，19世纪的“老府城音”可以视为现今各个口音的超集。并且，相比于人口频繁流动的平原地区，分布在丘陵山地的府城音，口音的演变较慢，因此也更稳定。


### 歹看正字法(Pain-Kuan Orthography,PKO)

潮汕话并非官方语言，因此没有人为指定的语言规范和正字标准。潮汕人在影视作品的字幕以及互联网上的文章、文字评论，甚至某一些专家的关于民俗、方言的论文里，通常都用谐音字来表示。

少部分情况下，谐音字有可取之处，例如，自己人写成“胶己人”，男人写成"打埠"，姘头、奸夫写成“老衍”(本字是“嫪毐”，战国时期的奸夫)，迎老爷写成"营老爷"等等，倒是无伤大雅，甚至还更容易看懂。


但是多数情况下，使用谐音字既不统一，也不准确；而专家们考证的本字或者正字方案，也存在明显的不足和缺漏，如多音字过多，词义与现代普通话冲突，仍然严重的有音无字现象，合音字问题，训读字、俗写字或异体字导致书写不统一的问题等。

综上所述，我需要对现有的专家方案进行改进，以减少多音字数量、减少词汇冲突和歧义、减少同一个字担负太多词义、统一写法为宗旨，构建起一套书写标准，以便于潮汕话的汉字-拼音转换，更多内容请看[歹看正字法](./doc/readme.md)


### 本项目存在的一些不足：

- 1、所有资料基本由一人爬取、整理、组织，不可避免存在一定的疏漏和错误。

- 2、本人非汉语言专业，对声韵学的理解可能存在不足。

- 3、本项目暂不支持潮汕话连读的变调处理，所有拼音输出均保持原调。这是因为：
    - 不同地区的变调规律不一定一致
    - 具体的变调，往往取决于说话人的主观决定、断句或语境
    - 变调时，该字的音调常常不在潮汕话的8个基础音调之内。若用更细致的调值法，则工程量会更大

- 4、不包括潮普惠的练江音，因为与韩江音、榕江音差别大，视为异常点
- 5、本工具的转换映射均采用字典暴力映射，初始加载效率较低，有待优化


### 致谢

pujdict： https://pujdict.sourceforge.io/
潮州音字典：http://www.czyzd.com/
潮州母语网/潮典： https://www.mogher.com/
learnteochew： https://learnteochew.com/
汉语国学网：https://www.hanyuguoxue.com/
词典网/澳典：https://zidian.odict.net/bujian/
字统网：https://zi.tools/