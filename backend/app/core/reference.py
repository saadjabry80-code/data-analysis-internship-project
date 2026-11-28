"""Reference data: YouTube video categories and ISO country codes.

Category IDs follow the YouTube Data API v3 ``videoCategories`` resource. The
mapping below is the default used when a dataset only carries numeric IDs; it is
never used to *invent* categories. When a Kaggle ``XX_category_id.json`` file or
a live ``videoCategories.list`` response is available, that mapping takes
precedence (see :func:`parse_category_json`).
"""
from __future__ import annotations

import json
from typing import Any

YOUTUBE_CATEGORIES: dict[int, str] = {
    1: "Film & Animation",
    2: "Autos & Vehicles",
    10: "Music",
    15: "Pets & Animals",
    17: "Sports",
    18: "Short Movies",
    19: "Travel & Events",
    20: "Gaming",
    21: "Videoblogging",
    22: "People & Blogs",
    23: "Comedy",
    24: "Entertainment",
    25: "News & Politics",
    26: "Howto & Style",
    27: "Education",
    28: "Science & Technology",
    29: "Nonprofits & Activism",
    30: "Movies",
    31: "Anime/Animation",
    32: "Action/Adventure",
    33: "Classics",
    34: "Comedy (Movies)",
    35: "Documentary",
    36: "Drama",
    37: "Family",
    38: "Foreign",
    39: "Horror",
    40: "Sci-Fi/Fantasy",
    41: "Thriller",
    42: "Shorts",
    43: "Shows",
    44: "Trailers",
}

# ISO 3166-1 alpha-2 -> (name, alpha-3). Alpha-3 is used by the choropleth map.
COUNTRIES: dict[str, tuple[str, str]] = {
    "US": ("United States", "USA"), "GB": ("United Kingdom", "GBR"),
    "CA": ("Canada", "CAN"), "DE": ("Germany", "DEU"), "FR": ("France", "FRA"),
    "IN": ("India", "IND"), "JP": ("Japan", "JPN"), "KR": ("South Korea", "KOR"),
    "MX": ("Mexico", "MEX"), "RU": ("Russia", "RUS"), "BR": ("Brazil", "BRA"),
    "AU": ("Australia", "AUS"), "ES": ("Spain", "ESP"), "IT": ("Italy", "ITA"),
    "NL": ("Netherlands", "NLD"), "SE": ("Sweden", "SWE"), "NO": ("Norway", "NOR"),
    "PL": ("Poland", "POL"), "TR": ("Turkey", "TUR"), "ID": ("Indonesia", "IDN"),
    "PH": ("Philippines", "PHL"), "TH": ("Thailand", "THA"), "VN": ("Vietnam", "VNM"),
    "SA": ("Saudi Arabia", "SAU"), "AE": ("United Arab Emirates", "ARE"),
    "EG": ("Egypt", "EGY"), "NG": ("Nigeria", "NGA"), "ZA": ("South Africa", "ZAF"),
    "KE": ("Kenya", "KEN"), "AR": ("Argentina", "ARG"), "CO": ("Colombia", "COL"),
    "CL": ("Chile", "CHL"), "PE": ("Peru", "PER"), "PK": ("Pakistan", "PAK"),
    "BD": ("Bangladesh", "BGD"), "MY": ("Malaysia", "MYS"), "SG": ("Singapore", "SGP"),
    "TW": ("Taiwan", "TWN"), "HK": ("Hong Kong", "HKG"), "IE": ("Ireland", "IRL"),
    "NZ": ("New Zealand", "NZL"), "PT": ("Portugal", "PRT"), "BE": ("Belgium", "BEL"),
    "CH": ("Switzerland", "CHE"), "AT": ("Austria", "AUT"), "DK": ("Denmark", "DNK"),
    "FI": ("Finland", "FIN"), "UA": ("Ukraine", "UKR"), "IL": ("Israel", "ISR"),
}


def country_name(code: str) -> str:
    return COUNTRIES.get(code, (code, code))[0]


def country_iso3(code: str) -> str | None:
    entry = COUNTRIES.get(code)
    return entry[1] if entry else None


def is_valid_country_code(code: Any) -> bool:
    return isinstance(code, str) and len(code) == 2 and code.isalpha() and code.isupper()


def parse_category_json(payload: str | bytes | dict) -> dict[int, str]:
    """Parse a Kaggle ``*_category_id.json`` file or a videoCategories.list response."""
    data = json.loads(payload) if isinstance(payload, (str, bytes)) else payload
    out: dict[int, str] = {}
    for item in data.get("items", []):
        try:
            out[int(item["id"])] = str(item["snippet"]["title"])
        except (KeyError, ValueError, TypeError):
            continue
    return out


def category_name_for(category_id: Any, overrides: dict[int, str] | None = None) -> str | None:
    try:
        cid = int(category_id)
    except (TypeError, ValueError):
        return None
    if overrides and cid in overrides:
        return overrides[cid]
    return YOUTUBE_CATEGORIES.get(cid)


def category_id_for_name(name: str) -> int | None:
    norm = _norm(name)
    for cid, cname in YOUTUBE_CATEGORIES.items():
        if _norm(cname) == norm:
            return cid
    aliases = {"music": 10, "gaming": 20, "sports": 17, "education": 27, "comedy": 23,
               "entertainment": 24, "news": 25, "technology": 28, "tech": 28,
               "science": 28, "people": 22, "blogs": 22, "howto": 26, "film": 1}
    return aliases.get(norm)


def _norm(s: str) -> str:
    return "".join(ch for ch in str(s).lower() if ch.isalnum())
