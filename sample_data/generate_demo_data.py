"""Generate SYNTHETIC demo datasets in the Kaggle "Trending YouTube Video Statistics" format.

These files are for testing and demonstration only. Every value is randomly
generated; nothing here is a real YouTube statistic. Imports of these files are
tagged ``source_type='demo'`` and the UI labels them as demo data.

The generator deliberately injects dirty rows (duplicates, bad dates, "1,234"
numbers, missing IDs, "N/A" views) so the cleaning pipeline has work to do.

Usage:  python generate_demo_data.py [--days 60] [--out .]
"""
from __future__ import annotations

import argparse
import csv
import random
import string
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import numpy as np

COUNTRIES = {
    "US": {"slots": 45, "lang": "en", "weights": {10: 18, 24: 22, 23: 8, 20: 7, 17: 8, 25: 9, 22: 10, 26: 6, 28: 6, 27: 3, 1: 3}},
    "GB": {"slots": 40, "lang": "en", "weights": {10: 20, 24: 20, 23: 9, 17: 12, 25: 10, 22: 9, 20: 6, 26: 5, 28: 5, 1: 4}},
    "IN": {"slots": 45, "lang": "hi", "weights": {24: 30, 10: 18, 25: 14, 22: 10, 23: 8, 1: 6, 17: 5, 27: 5, 28: 4}},
    "DE": {"slots": 35, "lang": "de", "weights": {24: 22, 22: 16, 10: 12, 20: 12, 23: 10, 25: 10, 17: 8, 26: 6, 28: 4}},
    "JP": {"slots": 35, "lang": "ja", "weights": {24: 26, 20: 18, 10: 14, 22: 12, 1: 10, 23: 8, 17: 6, 25: 6}},
}
CAT_NAMES = {1: "Film", 10: "Music", 17: "Sports", 20: "Gaming", 22: "Vlog", 23: "Comedy", 24: "Show",
             25: "News", 26: "Howto", 27: "Education", 28: "Tech"}
# mean extra trending days per category (geometric persistence)
PERSIST = {10: 0.82, 24: 0.7, 23: 0.68, 20: 0.6, 17: 0.5, 25: 0.42, 22: 0.62, 26: 0.66, 28: 0.64, 27: 0.6, 1: 0.72}
VIEW_MU = {10: 14.2, 24: 13.3, 23: 13.0, 20: 12.7, 17: 12.8, 25: 12.4, 22: 12.6, 26: 12.5, 28: 12.8, 27: 12.2, 1: 13.4}

EN = {
    10: ["{artist} - {song} (Official Music Video)", "{artist} - {song} [Official Audio]", "{artist} ft. {artist2} - {song}",
         "{artist} - {song} LIVE at the {place}"],
    24: ["The {adj} {thing} Challenge", "We tried the {adj} {thing} and it went wrong", "{celeb} reacts to {thing}",
         "Best moments of the {place} show", "Inside the {adj} {thing} nobody talks about"],
    23: ["When your {thing} is too {adj}", "The worst {thing} ever made", "{celeb} does stand-up about {thing}"],
    20: ["I beat the {adj} boss in {game}", "{game} - new update is amazing", "Why {game} is dying",
         "{game} world record speedrun"],
    17: ["{team} vs {team2} | Highlights", "{team} win the final in stunning comeback", "{team} lose again: what went wrong"],
    25: ["Breaking: {adj} storm hits {place}", "Crisis in {place} as prices rise", "{place} election results explained",
         "Police investigate attack in {place}"],
    22: ["My {adj} morning routine", "I quit my job to travel {place}", "A day in my life in {place}",
         "Moving to {place}: honest thoughts"],
    26: ["How to make the perfect {food}", "10 {adj} {thing} hacks", "Easy {food} recipe in 10 minutes"],
    28: ["{gadget} review: is it worth it?", "{gadget} vs {gadget2} - which is best?", "Unboxing the new {gadget}"],
    27: ["Why the {thing} matters | Explained", "The history of {place} in 10 minutes", "How {thing} actually works"],
    1: ["{film} - Official Trailer", "{film} Final Trailer (2026)", "Making of {film}"],
}
WORDS = {
    "artist": ["Nova Ray", "The Midnight Owls", "Kira Blue", "Jae Park", "Luna Vale", "DJ Orbit", "Amara", "Silver Coast"],
    "song": ["Golden Hour", "Never Again", "Paper Hearts", "Wildfire", "Neon Rain", "Slow Dance", "Broken Glass", "Happy Now"],
    "adj": ["amazing", "terrible", "weird", "beautiful", "scary", "perfect", "crazy", "sad", "incredible", "ugly", "huge"],
    "thing": ["pizza", "camera", "house", "robot", "school", "car", "phone", "wedding", "budget", "garden"],
    "celeb": ["Max Rivera", "Ella Stone", "Ken Ito", "Priya Shah", "Leo Grant"],
    "place": ["Lisbon", "Texas", "Seoul", "London", "Mumbai", "Berlin", "Tokyo", "Sydney", "Lagos"],
    "game": ["Skyforge", "Pixel Kingdoms", "Neon Racers", "Dragon Rift"],
    "team": ["Rovers", "City", "United", "Falcons", "Tigers", "Wolves"],
    "food": ["pasta", "ramen", "pancakes", "curry", "tacos"],
    "gadget": ["Pixel 11", "Galaxy Fold 8", "iPad Air", "Steam Deck 2", "AirPods X"],
    "film": ["The Last Signal", "Moonfall Bay", "Iron Petals", "Quiet Hours"],
}
HI = ["{place} में बड़ी खबर", "मेरी नई {thing} कहानी", "सबसे मजेदार वीडियो", "आज का सबसे बड़ा मैच", "नया गाना 2026", "दुखद घटना {place}"]
DE = ["Das {adj} Experiment mit meinem {thing}", "Die besten Momente der Show", "Warum ich nicht mehr {thing} kaufe",
      "Neue Musik von {artist}", "Wir testen das {thing} für eine Woche"]
JA = ["{place}で一番おいしいラーメン", "新しいゲーム実況 第{n}回", "最高の瞬間まとめ", "公式ミュージックビデオ", "衝撃の結末"]


def vid(rng: random.Random) -> str:
    return "".join(rng.choice(string.ascii_letters + string.digits + "-_") for _ in range(11))


def fill(tpl: str, rng: random.Random) -> str:
    out = tpl
    for key, opts in WORDS.items():
        for suffix in ("2", ""):
            tag = "{" + key + suffix + "}"
            while tag in out:
                out = out.replace(tag, rng.choice(opts), 1)
    for k in ("team2", "gadget2", "artist2"):
        out = out.replace("{" + k + "}", rng.choice(WORDS[k[:-1]]))
    return out.replace("{n}", str(rng.randint(2, 90)))


def make_title(cat: int, lang: str, rng: random.Random) -> str:
    if lang == "hi" and rng.random() < 0.45:
        return fill(rng.choice(HI), rng)
    if lang == "de" and rng.random() < 0.5:
        return fill(rng.choice(DE), rng)
    if lang == "ja" and rng.random() < 0.55:
        return fill(rng.choice(JA), rng)
    t = fill(rng.choice(EN.get(cat, EN[24])), rng)
    if rng.random() < 0.12:
        t = t.upper()
    if rng.random() < 0.15:
        t += " !!"
    return t


def generate(days: int, out: Path, seed: int = 7, start: date = date(2026, 8, 1)) -> list[Path]:
    rng = random.Random(seed)
    nrng = np.random.default_rng(seed)
    global_hits: list[dict] = []  # music videos that trend in several countries
    files = []
    for country, cfg in COUNTRIES.items():
        cats, weights = zip(*cfg["weights"].items())
        active: list[dict] = []
        rows = []
        for d in range(days):
            day = start + timedelta(days=d)
            # carry over videos that keep trending
            active = [v for v in active if rng.random() < PERSIST[v["cat"]]]
            while len(active) < cfg["slots"] + rng.randint(-4, 4):
                if global_hits and rng.random() < 0.06:
                    base = rng.choice(global_hits)
                    if any(a["id"] == base["id"] for a in active):
                        continue
                    v = dict(base, views=base["views"] * rng.uniform(0.6, 1.1), age=0)
                else:
                    cat = rng.choices(cats, weights)[0]
                    pub = datetime.combine(day - timedelta(days=rng.randint(0, 2)), datetime.min.time(),
                                           tzinfo=timezone.utc) + timedelta(hours=float(nrng.choice(
                                               range(24), p=_hour_probs())), minutes=rng.randint(0, 59))
                    views = float(nrng.lognormal(VIEW_MU[cat], 1.0))
                    v = {"id": vid(rng), "cat": cat, "title": make_title(cat, cfg["lang"], rng),
                         "channel": f"{CAT_NAMES[cat]} Channel {rng.randint(1, 60)}", "pub": pub, "views": views,
                         "like_ratio": float(np.clip(nrng.normal(0.035 if cat != 25 else 0.015, 0.012), 0.002, 0.15)),
                         "comment_ratio": float(np.clip(nrng.normal(0.004, 0.002), 0.0002, 0.03)),
                         "tags": "|".join(f'"{t}"' for t in rng.sample(sum(WORDS.values(), []), 4)), "age": 0,
                         "comments_disabled": rng.random() < 0.02}
                    if cat == 10 and rng.random() < 0.25:
                        global_hits.append(v)
                active.append(v)
            for v in active:
                v["views"] *= (1 + rng.uniform(0.1, 0.6) / v["age"]) if v["age"] else 1
                v["age"] += 1
                likes = int(v["views"] * v["like_ratio"])
                comments = 0 if v["comments_disabled"] else int(v["views"] * v["comment_ratio"])
                rows.append([v["id"], day.strftime("%y.%d.%m"), v["title"], v["channel"], v["cat"],
                             v["pub"].strftime("%Y-%m-%dT%H:%M:%S.000Z"), v["tags"], int(v["views"]), likes,
                             int(likes * 0.05), comments, f"https://i.ytimg.com/vi/{v['id']}/default.jpg",
                             str(v["comments_disabled"]), "False", "False", f"Synthetic demo video in category {v['cat']}."])
        # --- inject dirty data
        for r in rng.sample(rows, max(1, len(rows) // 100)):
            rows.append(list(r))                      # duplicate snapshot
        for r in rng.sample(rows, 5):
            r[7] = f"{int(r[7]):,}"                    # "1,234,567"
        for r in rng.sample(rows, 3):
            r[0] = ""                                  # missing video id
        for r in rng.sample(rows, 3):
            r[1] = "99.99.99"                          # invalid trending date
        for r in rng.sample(rows, 2):
            r[7] = "N/A"                               # missing views
        rng.shuffle(rows)
        path = out / f"{country}videos_demo.csv"
        with path.open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh)
            w.writerow(["video_id", "trending_date", "title", "channel_title", "category_id", "publish_time", "tags",
                        "views", "likes", "dislikes", "comment_count", "thumbnail_link", "comments_disabled",
                        "ratings_disabled", "video_error_or_removed", "description"])
            w.writerows(rows)
        files.append(path)
    return files


def _hour_probs() -> list[float]:
    base = np.array([2, 1.5, 1, 1, 1, 1.2, 1.5, 2, 2.5, 3, 3.5, 4, 5, 5.5, 6, 6.5, 7, 6.5, 5.5, 5, 4.5, 4, 3.5, 3])
    return (base / base.sum()).tolist()


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=60)
    ap.add_argument("--out", default=str(Path(__file__).parent))
    a = ap.parse_args()
    for p in generate(a.days, Path(a.out)):
        print("wrote", p)
