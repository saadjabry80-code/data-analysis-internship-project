"""Keyword, phrase and tag extraction."""
from __future__ import annotations

import re
from collections import Counter
from typing import Iterable

import pandas as pd

from .sentiment import _STOPWORDS, emotional_words

YOUTUBE_NOISE = {
    "official", "video", "videos", "music", "mv", "m/v", "ft", "feat", "ft.", "feat.", "hd",
    "hq", "full", "audio", "lyric", "lyrics", "trailer", "teaser", "episode", "ep", "part",
    "vs", "new", "amp", "quot", "x", "s", "t", "re", "ll", "ve", "d", "m", "w", "le", "la",
    "de", "el", "y", "e", "o", "u", "ka", "ki", "ke", "hai", "se",
}
STOPWORDS: set[str] = set().union(*_STOPWORDS.values()) | YOUTUBE_NOISE | {
    "an", "or", "as", "by", "that", "was", "were", "has", "have", "had", "but", "if", "so",
    "out", "up", "about", "into", "than", "then", "them", "they", "he", "she", "his", "her",
    "our", "its", "who", "when", "where", "which", "just", "get", "got", "one", "two", "after",
    "before", "more", "here", "there", "over", "day", "time", "now", "every", "only", "make",
}

_TOKEN = re.compile(r"[^\W\d_][\w'’\-]*[^\W_]|[^\W\d_]", re.UNICODE)


def tokenize(text: str) -> list[str]:
    if not isinstance(text, str):
        return []
    return [t.lower().strip("'’-") for t in _TOKEN.findall(text)]


def content_tokens(text: str) -> list[str]:
    return [t for t in tokenize(text) if len(t) > 1 and t not in STOPWORDS and not t.isdigit()]


def top_keywords(texts: Iterable[str], n: int = 30) -> list[dict]:
    """Document frequency: how many titles contain the keyword (avoids repeated-word inflation)."""
    counter: Counter[str] = Counter()
    docs = 0
    for t in texts:
        docs += 1
        counter.update(set(content_tokens(t)))
    return [{"term": k, "count": c, "share": round(c / docs, 4) if docs else 0}
            for k, c in counter.most_common(n)]


def top_phrases(texts: Iterable[str], n: int = 20) -> list[dict]:
    counter: Counter[str] = Counter()
    for t in texts:
        toks = content_tokens(t)
        counter.update(set(f"{a} {b}" for a, b in zip(toks, toks[1:])))
    return [{"term": k, "count": c} for k, c in counter.most_common(n) if c > 1]


def top_tags(tag_strings: Iterable[str], n: int = 30) -> list[dict]:
    counter: Counter[str] = Counter()
    for s in tag_strings:
        if isinstance(s, str) and s:
            counter.update(set(t.strip().lower() for t in s.split("|") if t.strip()))
    return [{"term": k, "count": c} for k, c in counter.most_common(n)]


def top_emotional_words(texts: Iterable[str], n: int = 20) -> list[dict]:
    counter: Counter[str] = Counter()
    for t in texts:
        counter.update(set(emotional_words(t)))
    return [{"term": k, "count": c} for k, c in counter.most_common(n)]


def keywords_by_group(df: pd.DataFrame, group_col: str, text_col: str = "title",
                      n: int = 8, min_docs: int = 5) -> list[dict]:
    out = []
    for key, g in df.groupby(group_col, dropna=True):
        if len(g) < min_docs:
            continue
        out.append({"group": key, "n": int(len(g)), "keywords": top_keywords(g[text_col], n)})
    return sorted(out, key=lambda d: -d["n"])


def emerging_keywords(recent: Iterable[str], previous: Iterable[str], n: int = 15,
                      min_count: int = 3) -> list[dict]:
    """Keywords whose document share grew most between two periods (smoothed ratio)."""
    rec = list(recent)
    prev = list(previous)
    if not rec or not prev:
        return []
    rc: Counter[str] = Counter()
    pc: Counter[str] = Counter()
    for t in rec:
        rc.update(set(content_tokens(t)))
    for t in prev:
        pc.update(set(content_tokens(t)))
    rows = []
    for term, c in rc.items():
        if c < min_count:
            continue
        r_share = c / len(rec)
        p_share = pc.get(term, 0) / len(prev)
        lift = (r_share + 1e-3) / (p_share + 1e-3)
        rows.append({"term": term, "recent_count": c, "previous_count": pc.get(term, 0),
                     "recent_share": round(r_share, 4), "previous_share": round(p_share, 4),
                     "lift": round(lift, 2)})
    rows.sort(key=lambda d: (-d["lift"], -d["recent_count"]))
    return rows[:n]
