from app.core import keywords as kw
from app.core import sentiment as s


def test_language_detection_scripts_and_stopwords():
    assert s.detect_language("मेरी नई कहानी")[0] == "hi"
    assert s.detect_language("新しいゲーム実況 第3回")[0] == "ja"
    assert s.detect_language("Привет мир, это видео")[0] == "ru"
    assert s.detect_language("Das ist nicht mein Auto und ich bin")[0] == "de"
    assert s.detect_language("How to make the best pizza in the world")[0] == "en"
    assert s.detect_language("")[0] == "und"


def test_lexicon_polarity_negation_and_boosters():
    b = s.LexiconBackend()
    (lp, sp), (ln, sn), (lneg, sneg), (lneu, _) = b.score(
        ["This is amazing!", "This is not amazing", "Worst crash ever, terrible", "Episode 4 upload"])
    assert lp == "positive" and sp > 0.3
    assert ln == "negative" and sn < 0
    assert lneg == "negative" and sneg < -0.5
    assert lneu == "neutral"
    very = b.score(["very good"])[0][1]
    plain = b.score(["good"])[0][1]
    assert very > plain


def test_unsupported_languages_are_not_forced_through_english_model():
    res = s.analyze(["मेरी नई कहानी बहुत अच्छी", "I love this amazing video", "最高の瞬間まとめ"],
                    s.LexiconBackend())
    assert [r.label for r in res][0] == s.UNSUPPORTED
    assert res[1].label == "positive" and res[1].language == "en"
    assert res[2].label == s.UNSUPPORTED and res[2].language == "ja"


def test_backend_fallback_is_lexicon_when_nothing_installed():
    b = s.get_backend("lexicon")
    assert b.name == "builtin-lexicon-v1"


def test_keywords_document_frequency_and_stopwords():
    titles = ["Pizza pizza pizza recipe", "Best pizza in Lisbon", "Official music video", "Lisbon travel vlog"]
    top = {k["term"]: k["count"] for k in kw.top_keywords(titles)}
    assert top["pizza"] == 2          # counted once per title
    assert "official" not in top and "the" not in top
    assert top["lisbon"] == 2


def test_tags_and_emerging():
    assert kw.top_tags(["a|b", "A|c", None])[0] == {"term": "a", "count": 2}
    em = kw.emerging_keywords(["new robot launch"] * 5 + ["pizza"] * 2, ["pizza"] * 6 + ["robot"], min_count=3)
    assert em[0]["term"] in {"launch", "new", "robot"} or em[0]["term"] == "launch"
    assert all(e["lift"] > 0 for e in em)
