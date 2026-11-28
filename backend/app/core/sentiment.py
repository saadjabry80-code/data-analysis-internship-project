"""Title sentiment with language awareness.

Backends, chosen with ``SENTIMENT_BACKEND`` (auto | transformers | vader | lexicon):

* ``transformers`` — ``cardiffnlp/twitter-xlm-roberta-base-sentiment`` (multilingual,
  trained on tweets in ar/en/fr/de/hi/it/es/pt). Used for those languages only.
* ``vader`` — the VADER lexicon (English only); recorded as a baseline.
* ``lexicon`` — a small built-in English lexicon with negation and intensifiers.
  It exists so the app works offline; it is far less accurate than the others.

Language rule: text whose detected language the active backend does not support
is labelled ``unsupported`` — it is never silently run through an English model.
Latin-script text whose language cannot be determined (e.g. "BTS Dynamite MV")
is classified with the English backend and flagged ``language='und'`` so the UI
can show it separately.
"""
from __future__ import annotations

import os
import re
import unicodedata
from dataclasses import dataclass
from functools import lru_cache
from typing import Iterable, Protocol

LABELS = ("positive", "neutral", "negative")
UNSUPPORTED = "unsupported"

# ----------------------------------------------------------------- language detection
_STOPWORDS = {
    "en": {"the", "and", "you", "to", "of", "in", "is", "for", "on", "with", "my", "this", "how",
           "what", "i", "a", "we", "it", "your", "are", "be", "at", "from", "best", "new", "why",
           "me", "all", "official", "vs", "first", "can", "do", "don't", "will", "never", "ever"},
    "es": {"el", "la", "los", "las", "de", "que", "y", "en", "un", "una", "por", "con", "para",
           "es", "del", "lo", "mi", "como", "más", "pero", "su"},
    "fr": {"le", "la", "les", "de", "des", "et", "un", "une", "est", "pour", "dans", "que", "qui",
           "avec", "sur", "pas", "ce", "du", "au", "mon"},
    "de": {"der", "die", "das", "und", "ist", "nicht", "ich", "mit", "ein", "eine", "zu", "den",
           "von", "auf", "für", "im", "wie", "mein", "wir"},
    "pt": {"o", "os", "de", "que", "e", "do", "da", "em", "um", "uma", "para", "com", "não",
           "no", "na", "por", "mais", "meu"},
    "it": {"il", "di", "che", "e", "la", "per", "un", "una", "non", "con", "sono", "della", "mio"},
}

_SCRIPT_LANG = [
    ("DEVANAGARI", "hi"), ("CYRILLIC", "ru"), ("HANGUL", "ko"), ("HIRAGANA", "ja"),
    ("KATAKANA", "ja"), ("ARABIC", "ar"), ("THAI", "th"), ("TAMIL", "ta"), ("TELUGU", "te"),
    ("BENGALI", "bn"), ("GUJARATI", "gu"), ("KANNADA", "kn"), ("MALAYALAM", "ml"),
    ("GURMUKHI", "pa"), ("HEBREW", "he"), ("GREEK", "el"), ("CJK", "zh"),
]


def _script_counts(text: str) -> dict[str, int]:
    counts: dict[str, int] = {}
    for ch in text:
        if not ch.isalpha():
            continue
        try:
            name = unicodedata.name(ch)
        except ValueError:
            continue
        for key, lang in _SCRIPT_LANG:
            if name.startswith(key):
                counts[lang] = counts.get(lang, 0) + 1
                break
        else:
            if "LATIN" in name:
                counts["latin"] = counts.get("latin", 0) + 1
    return counts


@lru_cache(maxsize=1)
def _langdetect():
    try:
        from langdetect import DetectorFactory, detect_langs  # type: ignore

        DetectorFactory.seed = 0
        return detect_langs
    except Exception:
        return None


def detect_language(text: str) -> tuple[str, float]:
    """Return (ISO-639-1 code or 'und', confidence 0..1)."""
    if not text or not text.strip():
        return "und", 0.0
    counts = _script_counts(text)
    total = sum(counts.values()) or 1
    non_latin = {k: v for k, v in counts.items() if k != "latin"}
    if non_latin:
        lang, n = max(non_latin.items(), key=lambda kv: kv[1])
        # Japanese titles mix kana and kanji: any kana means Japanese.
        if lang == "zh" and counts.get("ja"):
            lang = "ja"
        if n / total >= 0.3:
            return lang, round(n / total, 2)

    detector = _langdetect()
    if detector is not None and len(text) >= 12:
        try:
            best = detector(text)[0]
            return best.lang.split("-")[0], round(best.prob, 2)
        except Exception:
            pass

    words = re.findall(r"[a-zà-ÿ']+", text.lower())
    if not words:
        return "und", 0.0
    scores = {lang: sum(w in sw for w in words) for lang, sw in _STOPWORDS.items()}
    lang, hits = max(scores.items(), key=lambda kv: kv[1])
    if hits == 0:
        return "und", 0.0
    second = sorted(scores.values())[-2]
    if hits == second:
        return ("en", 0.4) if scores["en"] == hits else ("und", 0.2)
    return lang, round(min(1.0, 0.4 + 0.15 * (hits - second)), 2)


# ----------------------------------------------------------------- backends
@dataclass
class SentimentResult:
    label: str          # positive | neutral | negative | unsupported
    score: float        # compound score in [-1, 1] (0 for unsupported)
    language: str
    model: str

    def to_dict(self) -> dict:
        return self.__dict__.copy()


class Backend(Protocol):
    name: str
    languages: set[str]

    def score(self, texts: list[str]) -> list[tuple[str, float]]: ...


_LEXICON: dict[str, float] = {
    # positive
    "love": 3.0, "loved": 2.9, "lovely": 2.8, "best": 3.0, "amazing": 3.1, "awesome": 3.1,
    "great": 3.1, "good": 1.9, "happy": 2.7, "happiest": 3.0, "fun": 2.3, "funny": 1.9,
    "beautiful": 2.9, "perfect": 2.7, "win": 2.8, "wins": 2.7, "won": 2.7, "winning": 2.4,
    "incredible": 2.8, "epic": 2.2, "wow": 2.8, "cute": 2.0, "excited": 2.2, "exciting": 2.2,
    "celebrate": 2.7, "celebration": 2.6, "success": 2.7, "joy": 2.8, "wonderful": 2.7,
    "fantastic": 2.6, "brilliant": 2.8, "hilarious": 1.7, "legendary": 2.0, "favorite": 2.0,
    "favourite": 2.0, "thank": 1.5, "thanks": 1.9, "hope": 1.9, "proud": 2.1, "free": 1.5,
    "magic": 2.1, "ultimate": 1.6, "inspiring": 2.6, "glow": 1.2, "yes": 1.7, "cool": 1.3,
    "nice": 1.8, "sweet": 2.0, "dream": 1.8, "victory": 2.8, "hero": 2.2, "masterpiece": 3.0,
    "smile": 2.0, "peace": 2.5, "laugh": 2.2, "satisfying": 2.0, "delicious": 2.7,
    # negative
    "hate": -2.7, "worst": -3.1, "bad": -2.5, "terrible": -2.1, "awful": -2.0, "sad": -2.1,
    "angry": -2.3, "fail": -2.5, "fails": -2.3, "failed": -2.3, "lose": -1.6, "lost": -1.3,
    "loses": -1.6, "dead": -3.3, "death": -2.9, "die": -2.9, "dies": -2.9, "died": -2.6,
    "kill": -3.7, "killed": -3.5, "killing": -3.4, "crash": -1.7, "disaster": -3.1,
    "scary": -2.2, "horror": -2.7, "fear": -2.2, "cry": -2.1, "crying": -2.1, "broke": -1.8,
    "broken": -2.1, "shocking": -1.6, "shock": -1.6, "attack": -2.1, "war": -2.9,
    "crisis": -3.1, "problem": -1.7, "wrong": -2.1, "ugly": -2.3, "pain": -2.3, "danger": -2.4,
    "dangerous": -2.1, "warning": -1.4, "scam": -2.7, "fake": -2.2, "destroyed": -2.5,
    "destroy": -2.5, "worse": -2.1, "lie": -1.6, "lies": -1.8, "nightmare": -1.9,
    "tragic": -3.0, "tragedy": -3.4, "victim": -2.6, "rip": -1.5, "stupid": -2.4, "never": -0.5,
    "sick": -2.3, "struggle": -1.8, "worried": -1.8, "arrested": -2.1, "banned": -2.0,
    "exposed": -1.2, "drama": -1.0, "cringe": -1.8, "regret": -1.9, "fired": -1.6,
}
_NEGATIONS = {"not", "no", "never", "dont", "don't", "isnt", "isn't", "wasnt", "wasn't",
              "cant", "can't", "won't", "wont", "without", "aint", "ain't", "nobody", "nothing"}
_BOOSTERS = {"very": 0.293, "so": 0.293, "really": 0.293, "extremely": 0.293, "super": 0.293,
             "most": 0.293, "absolutely": 0.293, "totally": 0.293, "insanely": 0.293,
             "slightly": -0.293, "kinda": -0.293, "somewhat": -0.293}


class LexiconBackend:
    """Small VADER-style lexicon scorer (English). Offline fallback, documented as such."""

    name = "builtin-lexicon-v1"
    languages = {"en", "und"}

    def _score_one(self, text: str) -> float:
        tokens = re.findall(r"[A-Za-z']+|[!?]", text)
        total = 0.0
        words = [t for t in tokens if t not in "!?"]
        for i, tok in enumerate(words):
            low = tok.lower()
            val = _LEXICON.get(low)
            if val is None:
                continue
            if tok.isupper() and len(tok) > 1 and not all(w.isupper() for w in words):
                val += 0.733 if val > 0 else -0.733
            for j in (1, 2, 3):
                if i - j < 0:
                    break
                prev = words[i - j].lower()
                if prev in _BOOSTERS:
                    b = _BOOSTERS[prev] * (1 if j == 1 else 0.95 if j == 2 else 0.9)
                    val += b if val > 0 else -b
                if prev in _NEGATIONS:
                    val *= -0.74
                    break
            total += val
        if total:
            excl = min(tokens.count("!"), 4) * 0.292
            total += excl if total > 0 else -excl
        return total / ((total * total + 15) ** 0.5)  # VADER normalization

    def score(self, texts: list[str]) -> list[tuple[str, float]]:
        out = []
        for t in texts:
            c = self._score_one(t)
            out.append((_label_from_compound(c), round(c, 4)))
        return out


class VaderBackend:
    name = "vader"
    languages = {"en", "und"}

    def __init__(self):
        from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer  # type: ignore

        self._sia = SentimentIntensityAnalyzer()

    def score(self, texts: list[str]) -> list[tuple[str, float]]:
        out = []
        for t in texts:
            c = self._sia.polarity_scores(t)["compound"]
            out.append((_label_from_compound(c), round(c, 4)))
        return out


class TransformersBackend:
    MODEL = os.getenv("SENTIMENT_MODEL", "cardiffnlp/twitter-xlm-roberta-base-sentiment")
    name = MODEL
    languages = {"ar", "en", "fr", "de", "hi", "it", "es", "pt", "und"}

    def __init__(self):
        from transformers import pipeline  # type: ignore

        self._pipe = pipeline("sentiment-analysis", model=self.MODEL, tokenizer=self.MODEL,
                              truncation=True, max_length=128, top_k=None)

    def score(self, texts: list[str]) -> list[tuple[str, float]]:
        out = []
        for scores in self._pipe(texts, batch_size=32):
            probs = {s["label"].lower(): s["score"] for s in scores}
            pos = probs.get("positive", probs.get("label_2", 0.0))
            neg = probs.get("negative", probs.get("label_0", 0.0))
            neu = probs.get("neutral", probs.get("label_1", 0.0))
            label = max((("positive", pos), ("neutral", neu), ("negative", neg)), key=lambda kv: kv[1])[0]
            out.append((label, round(pos - neg, 4)))
        return out


def _label_from_compound(c: float) -> str:
    if c >= 0.05:
        return "positive"
    if c <= -0.05:
        return "negative"
    return "neutral"


@lru_cache(maxsize=4)
def get_backend(preference: str | None = None) -> Backend:
    pref = (preference or os.getenv("SENTIMENT_BACKEND", "auto")).lower()
    order = {"auto": ["transformers", "vader", "lexicon"], "transformers": ["transformers", "lexicon"],
             "vader": ["vader", "lexicon"], "lexicon": ["lexicon"]}.get(pref, ["lexicon"])
    for name in order:
        try:
            if name == "transformers":
                return TransformersBackend()
            if name == "vader":
                return VaderBackend()
            return LexiconBackend()
        except Exception:
            continue
    return LexiconBackend()


def baseline_backend() -> Backend | None:
    """VADER baseline for English, when installed (spec: VADER as an additional baseline)."""
    try:
        return VaderBackend()
    except Exception:
        return None


def analyze(texts: Iterable[str], backend: Backend | None = None) -> list[SentimentResult]:
    backend = backend or get_backend()
    texts = [t if isinstance(t, str) else "" for t in texts]
    langs = [detect_language(t)[0] for t in texts]
    idx = [i for i, l in enumerate(langs) if l in backend.languages and texts[i].strip()]
    scored = dict(zip(idx, backend.score([texts[i] for i in idx]))) if idx else {}
    results = []
    for i, (t, lang) in enumerate(zip(texts, langs)):
        if i in scored:
            label, score = scored[i]
            results.append(SentimentResult(label, score, lang, backend.name))
        else:
            results.append(SentimentResult(UNSUPPORTED, 0.0, lang, backend.name))
    return results


def emotional_words(text: str) -> list[str]:
    """Words in ``text`` carrying strong lexicon polarity (|score| ≥ 2)."""
    return [w for w in re.findall(r"[a-z']+", text.lower()) if abs(_LEXICON.get(w, 0)) >= 2.0]


def lexicon_polarity(word: str) -> float:
    return _LEXICON.get(word.lower(), 0.0)
