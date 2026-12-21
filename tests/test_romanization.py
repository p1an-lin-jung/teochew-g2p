"""拼音方案转换的测试。

运行：在仓库根目录执行 ``python -m unittest discover -s tests -v``。
只依赖标准库；与 pengim-js 的逐条对照测试需要 node，没有 node 时会自动跳过。
"""
import glob
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unicodedata
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from pypengim import romanization as R  # noqa: E402

ROMAN_DIR = os.path.join(ROOT, 'pypengim', 'data', 'romanization')


def nfc(text):
    return unicodedata.normalize('NFC', text)


def load_lexicon_syllables():
    """收集词典里出现过的全部潮拼音节。"""
    result = set()
    files = glob.glob(os.path.join(ROOT, 'pypengim', 'data', 'char_dict', '*.txt'))
    files += glob.glob(os.path.join(ROOT, 'pypengim', 'data', 'word_dict', '*.txt'))
    files += glob.glob(os.path.join(ROOT, 'pypengim', 'data', 'accent_convert', 'to_*.txt'))
    skip = ('mandarin_to_teochew', 'jieba_userdict')
    for path in files:
        if any(s in path for s in skip):
            continue
        with open(path, encoding='utf-8') as fr:
            for line in fr:
                line = line.strip()
                if not line or line.startswith('%') or '#' not in line:
                    continue
                for tok in re.split(r'[|\s]+', line.split('#', 1)[1]):
                    tok = tok.replace('*', '')
                    if re.fullmatch(r'[a-zê]+[1-8]', tok):
                        result.add(tok)
    return sorted(result)


def read_finals(path):
    """读取映射文件“% 韵母”小节（不含“韵母（推导）”）。"""
    out, in_finals = {}, False
    with open(path, encoding='utf-8') as fr:
        for line in fr:
            line = line.strip()
            if line.startswith('% 韵母'):
                in_finals = '推导' not in line
            elif line.startswith('% 声母') or line.startswith('% 纯鼻音') or line.startswith('% 声调'):
                in_finals = False
            elif in_finals and not line.startswith('%') and '#' in line:
                key, value = line.split('#', 1)
                out[key] = value
    return out


def ipa_key(ipa):
    """国际音标归一：忽略 ao/au、ɪ/i 和鼻化标记写法的差别。

    陈恩泉原书把自成音节鼻音 ng 记作 [ũɯ]，本仓库 IPA 记作 [ɯ̃]，这里视为等同。
    """
    decomposed = unicodedata.normalize('NFD', ipa.replace('ũɯ', 'ɯ̃'))
    nasal = '\u0303' in decomposed or '\u0329' in decomposed
    decomposed = decomposed.replace('\u0303', '').replace('\u0329', '')
    decomposed = decomposed.replace('ɪ', 'i').replace('ao', 'au')
    return nfc(decomposed) + ('~' if nasal else '')


# 词典里已知的两处疑似笔误（F 的注音 fuh4、"月全食"的 ghueh8），不属于方案缺口
KNOWN_BAD = {'fuh4', 'ghueh8'}


class TestSamples(unittest.TestCase):
    def test_default_is_pengim(self):
        self.assertEqual(R.convert_syllable('zui2'), 'zui2')
        self.assertEqual(R.convert_sequence('zui2 ng5'), 'zui2 ng5')

    def test_known_values(self):
        cases = {
            'puj': {'zui2': 'tsúi', 'ng5': 'n̂g', 'm7': 'm̄', 'ab8': 'a̍p', 'in1': 'iⁿ'},
            'pujn': {'zui2': 'tsui2', 'ciê3': 'tshie3', 'e1': 'ṳ1'},
            'pujs': {'zui2': 'tsui²', 'inh4': 'iⁿh⁴'},
            'fielde': {'zui2': 'cúi', 'ab8': 'âp', 'o1': 'o̤', 'ou1': 'o'},
            'ggn': {'zui2': 'jui2', 'ciê3': 'chie3', 'e1': 'eu1'},
            'ggns': {'zui2': 'jui²'},
            'dieghv': {'zui2': 'zui2', 'e1': 'v1', 'ciê3': 'cie3'},
            'chen': {'zui2': 'zui2', 'bhuê2': 'vue2', 'ng5': 'wn5', 'hng6': 'hwn6',
                     'ang1': 'aj1', 'ag4': 'ak4', 'ab8': 'ap8', 'in1': 'yin1', 'e5': 'w5'},
        }
        for scheme, items in cases.items():
            for src, expected in items.items():
                self.assertEqual(nfc(R.convert_syllable(src, scheme)), nfc(expected), (scheme, src))

    def test_gimzieh_finals(self):
        """金石韵 er/erh/ern：白话字写 or/orh/orⁿ，其它方案写 er/erh/ern。"""
        self.assertEqual(R.convert_syllable('der7', 'pujn'), 'tor7')
        self.assertEqual(R.convert_syllable('zerh4', 'pujn'), 'tsorh4')
        self.assertEqual(R.convert_syllable('zern1', 'pujn'), 'tsorⁿ1')
        self.assertEqual(R.convert_syllable('der7', 'ggn'), 'der7')
        self.assertEqual(R.convert_syllable('zerh4', 'dieghv'), 'zerh4')
        self.assertEqual(R.convert_syllable('zern1', 'chen'), 'zern1')
        self.assertEqual(R.convert_syllable('zerh4', 'fielde'), 'cerh')

    def test_alveolar_codas(self):
        """前鼻音：潮拼 -nd/-d，白话字 -n/-t；舌根韵尾 -ng/-g（-k）不受影响。"""
        pujn = {
            'zand1': 'tsan1', 'zad4': 'tsat4', 'ziênd1': 'tsien1', 'ziêd4': 'tsiet4',
            'zind1': 'tsin1', 'zid4': 'tsit4', 'zund1': 'tsun1', 'zud4': 'tsut4',
            'zend1': 'tsṳn1', 'zed4': 'tsṳt4', 'zuênd1': 'tsuen1', 'zuêd4': 'tsuet4',
            'zuand1': 'tsuan1', 'zuad4': 'tsuat4',
        }
        for src, expected in pujn.items():
            self.assertEqual(nfc(R.convert_syllable(src, 'pujn')), nfc(expected), src)
        self.assertEqual(nfc(R.convert_syllable('zind2', 'puj')), nfc('tsín'))
        self.assertEqual(nfc(R.convert_syllable('zad8', 'puj')), nfc('tsa̍t'))
        self.assertEqual(R.convert_syllable('zind1', 'pujs'), 'tsin¹')
        # 舌根韵尾保持原样
        self.assertEqual(R.convert_syllable('zing1', 'pujn'), 'tsing1')
        self.assertEqual(R.convert_syllable('zig4', 'pujn'), 'tsik4')
        # -nd 与鼻化韵 -n 不混淆
        self.assertEqual(R.convert_syllable('zin1', 'pujn'), 'tsiⁿ1')

    def test_illegal_syllable_kept(self):
        for scheme in R.SCHEMES:
            self.assertEqual(R.convert_syllable('abc', scheme), 'abc')
            self.assertEqual(R.convert_syllable('X', scheme), 'X')

    def test_unknown_scheme(self):
        with self.assertRaises(ValueError):
            R.convert_syllable('zui2', 'nope')

    def test_polyphone_sequence(self):
        self.assertEqual(R.convert_sequence('zui2|ng5 m7', 'pujn'), 'tsui2|ng5 m7')


class TestCoverage(unittest.TestCase):
    """词典里每个音节在每个方案里都必须有对应写法。"""

    def test_every_lexicon_syllable_mapped(self):
        syllables = [s for s in load_lexicon_syllables() if s not in KNOWN_BAD]
        self.assertGreater(len(syllables), 2000)
        for scheme, (filename, _, _) in R.SCHEMES.items():
            if filename is None:
                continue
            table = R._load_table(filename)
            for s in syllables:
                initial, final, _, is_nasal = R.split_syllable(s)
                if is_nasal:
                    self.assertIn(final, table['nas'], (scheme, s))
                    continue
                if initial:
                    self.assertIn(initial, table['ini'], (scheme, s))
                if final:
                    self.assertIn(final, table['fin'], (scheme, s))

    def test_no_collision_inside_scheme(self):
        """同一方案里，不同的潮拼韵母不能映射到同一个写法（否则无法区分）。
        斐尔德本身就把 iou/io、ou/o 等合并，单独豁免。"""
        for scheme, (filename, _, _) in R.SCHEMES.items():
            if filename is None or filename == 'fielde.txt':
                continue
            seen = {}
            for key, value in R._load_table(filename)['fin'].items():
                self.assertNotIn(value, seen, (scheme, key, seen.get(value)))
                seen[value] = key


class TestChenEnquan(unittest.TestCase):
    def test_chen_ipa_table_complete(self):
        """陈恩泉原表：18 个声母(含零声母)、51+44 个韵母，全部要进映射文件。"""
        section, ini, fin = None, [], []
        with open(os.path.join(ROMAN_DIR, 'chen_enquan_ipa.txt'), encoding='utf-8') as fr:
            for line in fr:
                line = line.strip()
                if line.startswith('% 声母'):
                    section = 'i'
                elif line.startswith('% 韵母（推导）'):
                    section = 'd'
                elif line.startswith('% 韵母'):
                    section = 'f'
                elif line and not line.startswith('%') and '#' in line:
                    if section == 'i':
                        ini.append(line)
                    elif section == 'f':
                        fin.append(line)
        self.assertEqual(len(ini), 17)   # 18 个声母去掉零声母
        self.assertEqual(len(fin), 95)   # 51 + 44

    def test_chen_matches_repo_ipa(self):
        """每个潮拼韵母换成陈恩泉写法后，再查陈恩泉的国际音标，必须等于本项目的国际音标。"""
        chen_ipa = read_finals(os.path.join(ROMAN_DIR, 'chen_enquan_ipa.txt'))
        chen_ipa.update(self._derived_ipa())
        chen_map = read_finals(os.path.join(ROMAN_DIR, 'chen_enquan.txt'))
        repo_ipa = read_finals(os.path.join(ROOT, 'pypengim', 'data', 'phonology', 'syllable_to_ipa.txt'))
        # syllable_to_ipa.txt 里 uêng 误写为 ueng，这里补上正确值再比对
        repo_ipa.update({'uêng': 'ueŋ'})
        self.assertEqual(set(chen_map), set(repo_ipa))
        for pinyin, chen_py in chen_map.items():
            self.assertIn(chen_py, chen_ipa, pinyin)
            self.assertEqual(ipa_key(chen_ipa[chen_py]), ipa_key(repo_ipa[pinyin]), (pinyin, chen_py))

    @staticmethod
    def _derived_ipa():
        out, in_derived = {}, False
        with open(os.path.join(ROMAN_DIR, 'chen_enquan_ipa.txt'), encoding='utf-8') as fr:
            for line in fr:
                line = line.strip()
                if line.startswith('% 韵母（推导）'):
                    in_derived = True
                elif line.startswith('% 声母') or (line.startswith('% 韵母') and '推导' not in line):
                    in_derived = False
                elif in_derived and not line.startswith('%') and '#' in line:
                    key, value = line.split('#', 1)
                    out[key] = value
        return out


class TestReverse(unittest.TestCase):
    """其它方案 -> 潮拼，以及任意两个方案互转。"""

    def test_known_values(self):
        cases = [('puj', 'tsúi', 'zui2'), ('puj', 'tsa̍p', 'zab8'), ('puj', 'n̂g', 'ng5'), ('puj', 'tsṳ̂', 'ze5'),
                 ('pujn', 'tsui2', 'zui2'), ('pujs', 'tsui²', 'zui2'), ('fielde', 'cúi', 'zui2'),
                 ('fielde', 'câp', 'zab8'), ('fielde', 'cûi', 'zui5'), ('ggn', 'jui2', 'zui2'),
                 ('ggns', 'jui²', 'zui2'), ('dieghv', 'v1', 'e1'), ('chen', 'ang1'.replace('ang1', 'aj1'), 'ang1')]
        for scheme, text, expected in cases:
            self.assertEqual(R.to_pengim_syllable(text, scheme), expected, (scheme, text))

    def test_unrecognized_returns_none(self):
        for scheme in ('puj', 'pujn', 'fielde', 'ggn', 'chen'):
            self.assertIsNone(R.to_pengim_syllable('xyz9', scheme))
            self.assertIsNone(R.to_pengim_syllable('', scheme))

    def test_round_trip_all_lexicon_syllables(self):
        """词典里每个音节：潮拼 -> 方案 -> 潮拼 必须得到原来的写法。"""
        # g1：词典里把 G 记成入声韵尾 + 1 调；hang8：非入声却是 8 调。这两个本来就不规则
        syllables = [s for s in load_lexicon_syllables() if s not in KNOWN_BAD | {'g1', 'hang8'}]
        for scheme in R.SCHEMES:
            if scheme == 'pengim':
                continue
            for s in syllables:
                self.assertEqual(R.to_pengim_syllable(R.convert_syllable(s, scheme), scheme), s, (scheme, s))

    def test_fielde_ambiguity_documented(self):
        """斐尔德 5 调与 8 调同写 ^，非入声的 8 调（hang8）还原成 5 调，这是方案本身的限制。"""
        self.assertEqual(R.convert_syllable('hang8', 'fielde'), R.convert_syllable('hang5', 'fielde'))

    def test_chen_wn_prefers_ng(self):
        """陈恩泉里 en 与 ng 都写 wn；词典里没有 -en 韵母，反向取 ng。"""
        self.assertEqual(R.to_pengim_syllable('wn5', 'chen'), 'ng5')
        self.assertEqual(R.to_pengim_syllable('hwn6', 'chen'), 'hng6')

    def test_convert_between(self):
        self.assertEqual(R.convert_between('tsúi kou2 m7', 'puj', 'pujn').split(' ')[0], 'tsui2')
        self.assertEqual(R.convert_between('cúi', 'fielde', 'puj'), 'tsúi')
        self.assertEqual(R.convert_between('jui2', 'ggn', 'chen'), 'zui2')
        self.assertEqual(R.convert_between('zui2|zab8', 'pengim', 'pujn'), 'tsui2|tsap8')
        self.assertEqual(R.convert_between('zui2', 'pengim', 'pengim'), 'zui2')
        # 无法识别的 token 不丢
        self.assertIn('xyz', R.convert_between('tsúi xyz', 'puj', 'ggn'))

    def test_every_pair_round_trip(self):
        sample = ['zui2', 'zab8', 'ng5', 'zê5', 'iêng1', 'zuai6', 'inh4', 'hm2', 'ciê3', 'bhuê2']
        for a in R.SCHEMES:
            for b in R.SCHEMES:
                for s in sample:
                    there = R.convert_between(s, 'pengim', a)
                    self.assertEqual(R.convert_between(R.convert_between(there, a, b), b, 'pengim'), s, (a, b, s))


NODE_PROBE = r"""
import { convertLine } from '%s';
import fs from 'fs';
console.error = () => {};
const syls = JSON.parse(fs.readFileSync(process.argv[2], 'utf8'));
const specs = [['puj', 'puj', false], ['pujn', 'pujn', false], ['pujs', 'pujn', true],
               ['ggn', 'ggn', false], ['ggns', 'ggn', true], ['dieghv', 'dieghv', false],
               ['fielde', 'fielde', false]];
const res = {};
for (const s of syls) {
  res[s] = {};
  for (const [k, to, sup] of specs) res[s][k] = convertLine(s, 'gdpi', to, sup);
}
fs.writeFileSync(process.argv[3], JSON.stringify(res));
"""


@unittest.skipUnless(shutil.which('node') and os.path.isdir(os.path.join(ROOT, 'pengim-js', 'src')),
                     '需要 node 和 pengim-js 才能逐条对照')
class TestAgainstPengimJs(unittest.TestCase):
    """白话字/斐尔德/潮语拼音/家己人的结果必须和 pengim-js 逐条一致。"""

    def test_same_as_pengim_js(self):
        syllables = [s for s in load_lexicon_syllables() if s not in KNOWN_BAD]
        js_path = os.path.join(ROOT, 'pengim-js', 'src', 'pengim.js')
        with tempfile.TemporaryDirectory() as tmp:
            script, inp, outp = (os.path.join(tmp, n) for n in ('probe.mjs', 'in.json', 'out.json'))
            with open(script, 'w', encoding='utf-8') as fw:
                fw.write(NODE_PROBE % js_path.replace('\\', '/'))
            with open(inp, 'w', encoding='utf-8') as fw:
                json.dump(syllables, fw, ensure_ascii=False)
            subprocess.run(['node', script, inp, outp], check=True, timeout=120)
            with open(outp, encoding='utf-8') as fr:
                expected = json.load(fr)

        compared = 0
        for s in syllables:
            for scheme, exp in expected[s].items():
                if exp.startswith('['):   # pengim-js 不支持的音节（金石韵 er 等）
                    continue
                self.assertEqual(nfc(R.convert_syllable(s, scheme)), nfc(exp), (scheme, s))
                compared += 1
        self.assertGreater(compared, 15000)


if __name__ == '__main__':
    unittest.main()
