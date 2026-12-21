"""模型模式：基于 g2pW 架构的潮州话多音字消歧模型（ONNX 版）。

模型主页：https://huggingface.co/panlr/teochew_g2pW_onnx
输入整句文本，输出每个字的府城音（本调）。多音字由模型结合上下文判断，单音字直接查表。

下载：
    python -m pypengim.g2pw download            # 下载到默认目录
    python -m pypengim.g2pw download --dir DIR  # 下载到指定目录

默认目录 ``~/.cache/pypengim/teochew_g2pW_onnx``，可用环境变量 ``PYPENGIM_MODEL_DIR`` 修改。
先访问 huggingface.co，连不上时自动改用镜像 hf-mirror.com；设置了 ``HF_ENDPOINT`` 时优先用它。

依赖 onnxruntime 和 numpy（``pip install onnxruntime numpy``，或 ``pip install .[model]``）。
不依赖 transformers：BERT 分词按字进行，这里自带了等价的简化实现。
"""
import os
import sys
import unicodedata
import urllib.error
import urllib.request

REPO_ID = 'panlr/teochew_g2pW_onnx'
MODEL_FILES = ('g2pw.onnx', 'vocab.txt', 'POLYPHONIC_CHARS.txt', 'MONOPHONIC_CHARS.txt')
DEFAULT_ENDPOINTS = ('https://huggingface.co', 'https://hf-mirror.com')


def default_model_dir():
    return os.environ.get('PYPENGIM_MODEL_DIR') or os.path.join(
        os.path.expanduser('~'), '.cache', 'pypengim', 'teochew_g2pW_onnx')


def _endpoints(endpoint=None):
    """候选下载站点：显式指定 > HF_ENDPOINT > huggingface.co > hf-mirror.com（去重）。"""
    result = []
    for ep in (endpoint, os.environ.get('HF_ENDPOINT'), *DEFAULT_ENDPOINTS):
        if ep and ep.rstrip('/') not in result:
            result.append(ep.rstrip('/'))
    return result


def is_model_ready(model_dir=None):
    model_dir = model_dir or default_model_dir()
    return all(os.path.isfile(os.path.join(model_dir, f)) for f in MODEL_FILES)


def _download_file(url, dest, timeout, quiet):
    tmp = dest + '.part'
    req = urllib.request.Request(url, headers={'User-Agent': 'pypengim'})
    with urllib.request.urlopen(req, timeout=timeout) as resp, open(tmp, 'wb') as fw:
        total = int(resp.headers.get('Content-Length') or 0)
        done = 0
        while True:
            chunk = resp.read(1 << 20)
            if not chunk:
                break
            fw.write(chunk)
            done += len(chunk)
            if not quiet and total > (1 << 20):
                sys.stderr.write('\r  {} {:.1f}/{:.1f} MB'.format(
                    os.path.basename(dest), done / 1048576, total / 1048576))
                sys.stderr.flush()
        if not quiet and total > (1 << 20):
            sys.stderr.write('\n')
    if total and done != total:
        os.remove(tmp)
        raise IOError('下载不完整：{} ({}/{} 字节)'.format(url, done, total))
    os.replace(tmp, dest)


def download_model(model_dir=None, endpoint=None, force=False, timeout=15, quiet=False):
    """下载模型文件到 model_dir，返回目录路径。

    依次尝试各站点（见 _endpoints），某个站点失败就换下一个；已存在的文件不重复下载（force=True 时重下）。
    """
    model_dir = model_dir or default_model_dir()
    os.makedirs(model_dir, exist_ok=True)
    todo = [f for f in MODEL_FILES if force or not os.path.isfile(os.path.join(model_dir, f))]
    if not todo:
        return model_dir

    errors = []
    for ep in _endpoints(endpoint):
        try:
            for name in list(todo):
                url = '{}/{}/resolve/main/{}'.format(ep, REPO_ID, name)
                if not quiet:
                    sys.stderr.write('下载 {}\n'.format(url))
                _download_file(url, os.path.join(model_dir, name), timeout, quiet)
                todo.remove(name)
            return model_dir
        except (urllib.error.URLError, OSError, ValueError) as e:   # 含超时、HTTP 错误
            errors.append('{}: {}'.format(ep, e))
            if not quiet:
                sys.stderr.write('  {} 无法访问（{}），尝试下一个站点\n'.format(ep, e))
    raise RuntimeError('模型下载失败：\n' + '\n'.join(errors) +
                       '\n可手动从 https://huggingface.co/{} 下载 {} 放到 {}'.format(
                           REPO_ID, ', '.join(MODEL_FILES), model_dir))


class _CharTokenizer:
    """与 transformers.BertTokenizer(do_lower_case=True) 对单个字符的分词结果一致。"""

    def __init__(self, vocab_path):
        with open(vocab_path, encoding='utf-8') as f:
            self.vocab = {line.rstrip('\n'): i for i, line in enumerate(f)}
        self.unk_id = self.vocab['[UNK]']
        self._cache = {}

    def _normalize(self, ch):
        cp = ord(ch)
        if cp == 0 or cp == 0xFFFD or (unicodedata.category(ch).startswith('C') and ch not in '\t\n\r'):
            return ''
        if ch.isspace():
            return ''
        ch = unicodedata.normalize('NFD', ch.lower())
        return ''.join(c for c in ch if unicodedata.category(c) != 'Mn')

    def _wordpiece(self, word):
        ids, start = [], 0
        while start < len(word):
            end = len(word)
            while end > start:
                piece = word[start:end] if start == 0 else '##' + word[start:end]
                if piece in self.vocab:
                    ids.append(self.vocab[piece])
                    break
                end -= 1
            else:
                return [self.unk_id]
            start = end
        return ids

    def char_ids(self, ch):
        if ch not in self._cache:
            word = self._normalize(ch)
            self._cache[ch] = (self._wordpiece(word) if word else []) or [self.unk_id]
        return self._cache[ch]

    def cls_sep(self):
        return self.vocab['[CLS]'], self.vocab['[SEP]']


class TeochewG2PW:
    """整句潮州话 G2P：多音字用模型消歧，单音字查表。输出府城音本调。"""

    def __init__(self, model_dir=None, auto_download=True, window_size=32, batch_size=64, endpoint=None):
        try:
            import numpy as np
            import onnxruntime as ort
        except ImportError as e:
            raise ImportError('模型模式需要 onnxruntime 和 numpy：pip install onnxruntime numpy') from e
        self._np = np

        model_dir = model_dir or default_model_dir()
        if not is_model_ready(model_dir):
            if not auto_download:
                raise FileNotFoundError('{} 下没有模型文件，请先运行 python -m pypengim.g2pw download'.format(model_dir))
            download_model(model_dir, endpoint=endpoint)
        self.model_dir = model_dir
        self.window_size = window_size
        self.batch_size = batch_size

        def read_pairs(name):
            with open(os.path.join(model_dir, name), encoding='utf-8') as f:
                return [line.rstrip('\n').split('\t', 1) for line in f if line.strip()]

        polyphonic = read_pairs('POLYPHONIC_CHARS.txt')
        self.labels = sorted(set('{} {}'.format(c, p) for c, p in polyphonic))
        label_index = {l: i for i, l in enumerate(self.labels)}
        self.char2phonemes = {}
        for char, phoneme in polyphonic:
            self.char2phonemes.setdefault(char, []).append(label_index['{} {}'.format(char, phoneme)])
        self.char_index = {c: i for i, c in enumerate(sorted(self.char2phonemes))}
        self.mono_dict = dict(read_pairs('MONOPHONIC_CHARS.txt'))

        self.tokenizer = _CharTokenizer(os.path.join(model_dir, 'vocab.txt'))
        opt = ort.SessionOptions()
        opt.graph_optimization_level = ort.GraphOptimizationLevel.ORT_ENABLE_ALL
        self.session = ort.InferenceSession(os.path.join(model_dir, 'g2pw.onnx'), sess_options=opt,
                                            providers=['CPUExecutionProvider'])

    def _infer_batch(self, texts, query_ids):
        np = self._np
        cls_id, sep_id = self.tokenizer.cls_sep()
        input_ids, masks, char_ids, pos_ids = [], [], [], []
        for text, qid in zip(texts, query_ids):
            start = max(0, qid - self.window_size // 2)
            end = min(len(text), qid + self.window_size // 2 + 1)
            text, qid = text[start:end], qid - start
            ids, qpos = [cls_id], 0
            for i, ch in enumerate(text):
                if i == qid:
                    qpos = len(ids)
                ids.extend(self.tokenizer.char_ids(ch))
            ids.append(sep_id)
            input_ids.append(ids)
            char = text[qid]
            mask = np.zeros(len(self.labels), dtype=np.float32)
            mask[self.char2phonemes[char]] = 1
            masks.append(mask)
            char_ids.append(self.char_index[char])
            pos_ids.append(qpos)

        L = max(len(x) for x in input_ids)
        ids_arr = np.zeros((len(input_ids), L), dtype=np.int64)
        attn = np.zeros((len(input_ids), L), dtype=np.int64)
        for i, x in enumerate(input_ids):
            ids_arr[i, :len(x)] = x
            attn[i, :len(x)] = 1
        probs = self.session.run(['probs'], {
            'input_ids': ids_arr, 'token_type_ids': np.zeros_like(ids_arr), 'attention_mask': attn,
            'phoneme_mask': np.stack(masks), 'char_ids': np.array(char_ids, dtype=np.int64),
            'position_ids': np.array(pos_ids, dtype=np.int64)})[0]
        return [self.labels[p].split(' ', 1)[1] for p in probs.argmax(axis=-1)]

    def predict(self, sentences):
        """输入一句（str）或多句（list），返回与字逐一对齐的读音列表；查不到读音的字（标点等）为 None。"""
        single = isinstance(sentences, str)
        if single:
            sentences = [sentences]
        results = [[None] * len(s) for s in sentences]
        queries = []
        for si, sent in enumerate(sentences):
            for ci, ch in enumerate(sent):
                if ch in self.char2phonemes:
                    queries.append((si, ci))
                elif ch in self.mono_dict:
                    results[si][ci] = self.mono_dict[ch]
        for i in range(0, len(queries), self.batch_size):
            chunk = queries[i:i + self.batch_size]
            preds = self._infer_batch([sentences[si] for si, _ in chunk], [ci for _, ci in chunk])
            for (si, ci), p in zip(chunk, preds):
                results[si][ci] = p
        return results[0] if single else results

    __call__ = predict


def _main(argv=None):
    import argparse
    parser = argparse.ArgumentParser(prog='python -m pypengim.g2pw', description='潮州话 g2pW 模型')
    sub = parser.add_subparsers(dest='cmd', required=True)
    p_dl = sub.add_parser('download', help='下载模型')
    p_dl.add_argument('--dir', default=None, help='保存目录，默认 ' + default_model_dir())
    p_dl.add_argument('--endpoint', default=None, help='指定站点，如 https://hf-mirror.com')
    p_dl.add_argument('--force', action='store_true', help='重新下载已存在的文件')
    p_run = sub.add_parser('predict', help='逐字输出读音（字@读音）')
    p_run.add_argument('text', nargs='+')
    p_run.add_argument('--dir', default=None)
    args = parser.parse_args(argv)

    if args.cmd == 'download':
        print(download_model(args.dir, endpoint=args.endpoint, force=args.force))
    else:
        g2p = TeochewG2PW(args.dir)
        for text in args.text:
            print(' '.join('{}@{}'.format(c, r) if r else c for c, r in zip(text, g2p(text))))


if __name__ == '__main__':
    _main()
