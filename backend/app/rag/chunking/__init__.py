import logging
import re
import unicodedata
from functools import lru_cache

import jieba

from app.core.config import CACHE

jieba.setLogLevel(logging.ERROR)
jieba.dt.tmp_dir = str(CACHE)
CACHE.mkdir(exist_ok=True)


def clean(text):
    text = unicodedata.normalize("NFKC", text).replace("\u200b", "")
    text = re.sub(r"中国大学\s*MOOC|[\uf000-\uf8ff]|[\x00-\x08]", "", text, flags=re.I)
    text = re.sub(r"(?m)^\s*(?:[•●➢◆➤]|n )\s*", "", text)
    text = re.sub(r"(?<=[\u3400-\u9fff])\s+(?=[\u3400-\u9fff])", "", text)
    return re.sub(r"[ \t]+", " ", text).strip()


@lru_cache(1)
def tokenizer():
    if (CACHE / "bge/tokenizer.json").exists():
        from tokenizers import Tokenizer

        tok = Tokenizer.from_file(str(CACHE / "bge/tokenizer.json"))
        tok.no_truncation()
        tok.no_padding()
        return tok


def offsets(text):
    if tokenizer():
        return tokenizer().encode(text, add_special_tokens=False).offsets
    return [m.span() for m in re.finditer(r"[a-zA-Z]{1,4}|[^\s]", text)]


def terms(text):
    return [
        s
        for s in jieba.cut_for_search(text.lower(), HMM=False)
        if re.search(r"[a-z0-9\u3400-\u9fff]", s)
    ]


def split(units, size, overlap):
    for unit in units:
        text = clean(unit["raw_text"])
        spans = offsets(text)
        i = 0
        while i < len(spans):
            stop = min(i + size, len(spans))
            if stop < len(spans):
                for j in range(stop, i + max(overlap + 1, int(size * 0.65)), -1):
                    if (
                        text[spans[j - 1][1] - 1] in "。！？；.!?"
                        or "\n" in text[spans[j - 1][1] : spans[j][0]]
                    ):
                        stop = j
                        break
            start = spans[i][0]
            part = text[start : spans[stop - 1][1]]
            if re.search(r"[a-zA-Z\u3400-\u9fff]", part):
                yield {
                    **unit,
                    "text": part,
                    "start": start,
                    "token_count": stop - i,
                    "terms": terms(part),
                }
            if stop >= len(spans):
                break
            i = stop - overlap
