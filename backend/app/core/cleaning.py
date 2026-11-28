"""Data ingestion and cleaning pipeline.

Design rules (from the product spec):
* The original upload is never modified; cleaning works on an in-memory copy.
* Rows are never silently discarded: every removal and modification is counted
  and attributed to a reason in the cleaning log.
"""
from __future__ import annotations

import io
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any

import numpy as np
import pandas as pd

from .reference import category_id_for_name, category_name_for, is_valid_country_code
from .schema_map import CANONICAL_FIELDS

ENCODINGS_TO_TRY = ["utf-8", "utf-8-sig", "cp1252", "latin-1"]
NULL_TOKENS = {"", "na", "n/a", "nan", "null", "none", "[none]", "-", "#n/a"}


# --------------------------------------------------------------------------- reading
@dataclass
class ReadResult:
    frame: pd.DataFrame
    encoding: str | None
    file_type: str


def read_tabular(data: bytes, filename: str) -> ReadResult:
    """Read CSV/TSV/Excel bytes into an all-string DataFrame, detecting encoding."""
    name = filename.lower()
    if name.endswith((".xlsx", ".xlsm", ".xls")):
        df = pd.read_excel(io.BytesIO(data), dtype=str, keep_default_na=False)
        return ReadResult(df, None, "excel")
    if not name.endswith((".csv", ".tsv", ".txt")):
        raise ValueError(f"Unsupported file type: {filename!r}. Use CSV, TSV or Excel.")

    sep = "\t" if name.endswith(".tsv") else None
    candidates = list(ENCODINGS_TO_TRY)
    try:
        import chardet  # optional

        guess = chardet.detect(data[:200_000]).get("encoding")
        if guess and guess.lower() not in candidates:
            candidates.insert(2, guess)
    except Exception:  # pragma: no cover - chardet missing or failed
        pass

    last_err: Exception | None = None
    for enc in candidates:
        try:
            text = data.decode(enc)
        except (UnicodeDecodeError, LookupError) as e:
            last_err = e
            continue
        df = pd.read_csv(io.StringIO(text), dtype=str, keep_default_na=False,
                         sep=sep, engine="python", on_bad_lines="warn")
        return ReadResult(df, enc, "csv")
    raise ValueError(f"Could not decode file with any supported encoding ({last_err})")


# --------------------------------------------------------------------------- parsers
_SUFFIX = {"k": 1e3, "m": 1e6, "b": 1e9}


def parse_count(value: Any) -> float:
    """Parse counts like ``1,234``, ``1 234``, ``1.2M``, ``3k``. Returns NaN if invalid."""
    if value is None:
        return np.nan
    if isinstance(value, (int, float, np.integer, np.floating)):
        return float(value) if value >= 0 else np.nan
    s = str(value).strip().lower().replace(" ", "").replace(" ", "")
    if s in NULL_TOKENS:
        return np.nan
    mult = 1.0
    if s and s[-1] in _SUFFIX:
        mult = _SUFFIX[s[-1]]
        s = s[:-1]
    # "1,234,567" (thousands) vs "1,5" (decimal comma) — counts are integers, so a
    # comma followed by exactly 3 digits is treated as a thousands separator.
    if re.fullmatch(r"\d{1,3}(,\d{3})+(\.\d+)?", s):
        s = s.replace(",", "")
    elif re.fullmatch(r"\d+,\d+", s):
        s = s.replace(",", ".")
    try:
        v = float(s) * mult
    except ValueError:
        return np.nan
    return v if v >= 0 and np.isfinite(v) else np.nan


_ISO_DURATION = re.compile(r"^P(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$")


def parse_duration_seconds(value: Any) -> float:
    """Parse ISO-8601 (PT4M13S), ``hh:mm:ss``/``mm:ss`` or plain seconds."""
    if value is None:
        return np.nan
    s = str(value).strip()
    if s.lower() in NULL_TOKENS:
        return np.nan
    m = _ISO_DURATION.match(s.upper())
    if m and any(m.groups()):
        d, h, mi, se = (int(x) if x else 0 for x in m.groups())
        return float(d * 86400 + h * 3600 + mi * 60 + se)
    if re.fullmatch(r"\d+(:\d{1,2}){1,2}", s):
        parts = [int(p) for p in s.split(":")]
        while len(parts) < 3:
            parts.insert(0, 0)
        return float(parts[0] * 3600 + parts[1] * 60 + parts[2])
    try:
        v = float(s)
        return v if v >= 0 else np.nan
    except ValueError:
        return np.nan


_KAGGLE_TRENDING = re.compile(r"^\d{2}\.\d{2}\.\d{2}$")  # yy.dd.mm


def parse_trending_dates(series: pd.Series) -> pd.Series:
    """Parse trending dates to naive dates (normalized midnight). Supports Kaggle yy.dd.mm."""
    s = series.astype("string").str.strip()
    out = pd.Series(pd.NaT, index=s.index, dtype="datetime64[ns]")
    kaggle = s.str.match(_KAGGLE_TRENDING.pattern, na=False)
    if kaggle.any():
        out.loc[kaggle] = pd.to_datetime(s[kaggle], format="%y.%d.%m", errors="coerce")
    rest = ~kaggle & s.notna()
    if rest.any():
        parsed = pd.to_datetime(s[rest], errors="coerce", utc=True, format="mixed")
        out.loc[rest] = parsed.dt.tz_convert(None)
    return out.dt.normalize()


def parse_timestamps_utc(series: pd.Series) -> pd.Series:
    """Parse timestamps; naive values are assumed to be UTC (as in the Kaggle and API data)."""
    s = series.astype("string").str.strip()
    s = s.where(~s.str.lower().isin(NULL_TOKENS), None)
    return pd.to_datetime(s, errors="coerce", utc=True, format="mixed")


def normalize_tags(value: Any) -> Any:
    """Kaggle tags look like ``"tag one"|"tag two"``; API tags arrive as a list."""
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return pd.NA
    if isinstance(value, (list, tuple)):
        parts = [str(t).strip() for t in value]
    else:
        s = str(value).strip()
        if s.lower() in NULL_TOKENS:
            return pd.NA
        sep = "|" if "|" in s else ("," if "," in s else "|")
        parts = [p.strip().strip('"').strip() for p in s.split(sep)]
    parts = [p for p in parts if p and p.lower() not in NULL_TOKENS]
    return "|".join(dict.fromkeys(parts)) if parts else pd.NA


# --------------------------------------------------------------------------- cleaning
@dataclass
class LogEntry:
    step: str
    level: str
    message: str
    affected_rows: int = 0

    def to_dict(self) -> dict:
        return self.__dict__.copy()


@dataclass
class CleanResult:
    frame: pd.DataFrame
    log: list[LogEntry] = field(default_factory=list)
    rows_in: int = 0
    rows_retained: int = 0
    rows_removed: int = 0
    rows_modified: int = 0
    removed_by_reason: dict[str, int] = field(default_factory=dict)

    def summary(self) -> dict:
        return {
            "rows_in": self.rows_in,
            "rows_retained": self.rows_retained,
            "rows_removed": self.rows_removed,
            "rows_modified": self.rows_modified,
            "removed_by_reason": self.removed_by_reason,
        }


def clean_dataframe(
    raw: pd.DataFrame,
    mapping: dict[str, str],
    *,
    source_type: str = "upload",
    country_hint: str | None = None,
    category_overrides: dict[int, str] | None = None,
    collected_at: datetime | None = None,
) -> CleanResult:
    """Standardize ``raw`` into the canonical schema. ``raw`` is not mutated."""
    res = CleanResult(frame=pd.DataFrame(), rows_in=len(raw))
    log = res.log.append
    collected_at = collected_at or datetime.now(timezone.utc)

    unknown = [c for c in mapping if c not in CANONICAL_FIELDS]
    if unknown:
        raise ValueError(f"Mapping targets unknown canonical fields: {unknown}")
    missing_src = [src for src in mapping.values() if src not in raw.columns]
    if missing_src:
        raise ValueError(f"Mapped source columns not in file: {missing_src}")

    df = pd.DataFrame(index=raw.index)
    for canon in CANONICAL_FIELDS:
        src = mapping.get(canon)
        df[canon] = raw[src].copy() if src is not None else pd.NA
    log(LogEntry("mapping", "info", f"Mapped {len(mapping)} columns to the canonical schema: "
                 + ", ".join(f"{k}←{v}" for k, v in mapping.items())))

    modified = pd.Series(False, index=df.index)

    # --- text fields: trim and convert null tokens
    for col in ["video_id", "title", "channel_title", "description", "thumbnail_url",
                "category_name", "country"]:
        s = df[col].astype("string")
        stripped = s.str.strip()
        stripped = stripped.where(~stripped.str.lower().isin(NULL_TOKENS), pd.NA)
        changed = (stripped.fillna("\0") != s.fillna("\0")) & s.notna() & stripped.notna()
        modified |= changed.fillna(False).astype(bool)
        df[col] = stripped

    # --- numeric fields
    for col in ["views", "likes", "comments"]:
        original = df[col]
        parsed = original.map(parse_count).astype("float64")
        was_present = original.notna() & (original.astype("string").str.strip().str.lower()
                                          .isin(NULL_TOKENS) == False)  # noqa: E712
        invalid = was_present.fillna(False) & parsed.isna()
        reformatted = was_present.fillna(False) & parsed.notna() & (
            original.astype("string").str.strip() != parsed.map(lambda v: f"{v:.0f}" if pd.notna(v) else "")
        )
        if invalid.any():
            log(LogEntry("numeric", "warning",
                         f"{int(invalid.sum())} '{col}' values were not valid non-negative numbers and were set to missing",
                         int(invalid.sum())))
        if reformatted.any():
            log(LogEntry("numeric", "info",
                         f"{int(reformatted.sum())} '{col}' values were reformatted (separators/suffixes removed)",
                         int(reformatted.sum())))
        modified |= invalid | reformatted
        df[col] = parsed

    # --- dates
    td_raw = df["trending_date"]
    df["trending_date"] = parse_trending_dates(td_raw)
    bad_td = td_raw.notna() & df["trending_date"].isna()
    if bad_td.any():
        log(LogEntry("dates", "warning", f"{int(bad_td.sum())} trending dates could not be parsed", int(bad_td.sum())))

    pub_raw = df["published_at"]
    df["published_at"] = parse_timestamps_utc(pub_raw)
    bad_pub = pub_raw.notna() & (pub_raw.astype("string").str.strip() != "") & df["published_at"].isna()
    if bad_pub.any():
        log(LogEntry("dates", "warning", f"{int(bad_pub.sum())} publish timestamps could not be parsed and were set to missing",
                     int(bad_pub.sum())))
        modified |= bad_pub.fillna(False)

    ca_raw = df["collected_at"]
    df["collected_at"] = parse_timestamps_utc(ca_raw)
    if df["collected_at"].isna().any():
        ts = pd.Timestamp(collected_at)
        ts = ts.tz_localize("UTC") if ts.tzinfo is None else ts.tz_convert("UTC")
        df["collected_at"] = df["collected_at"].fillna(ts)

    # Snapshot rows without a trending date but with a collection time use its date.
    fill_td = df["trending_date"].isna() & ca_raw.notna() & df["collected_at"].notna()
    if fill_td.any():
        df.loc[fill_td, "trending_date"] = df.loc[fill_td, "collected_at"].dt.tz_convert(None).dt.normalize()
        log(LogEntry("dates", "info", f"{int(fill_td.sum())} rows used the collection date as trending date",
                     int(fill_td.sum())))
        modified |= fill_td

    # --- country
    country = df["country"].astype("string").str.upper()
    if country_hint:
        hint = country_hint.upper()
        filled = country.isna()
        if filled.any():
            country = country.fillna(hint)
            log(LogEntry("country", "info", f"{int(filled.sum())} rows assigned country {hint} from the file name/hint",
                         int(filled.sum())))
    valid_c = country.map(lambda c: is_valid_country_code(c) if pd.notna(c) else False).astype(bool)
    country = country.where(valid_c, pd.NA)
    df["country"] = country

    # --- category
    cid = pd.to_numeric(df["category_id"], errors="coerce")
    # A "category" column holding numbers was mapped to category_name: move it.
    numeric_names = pd.to_numeric(df["category_name"], errors="coerce")
    move = cid.isna() & numeric_names.notna()
    if move.any():
        cid = cid.where(~move, numeric_names)
        df.loc[move, "category_name"] = pd.NA
    from_name = cid.isna() & df["category_name"].notna()
    if from_name.any():
        cid = cid.where(~from_name, df["category_name"].map(
            lambda n: category_id_for_name(n) if pd.notna(n) else None))
    df["category_id"] = pd.array(cid.round(), dtype="Int64")
    names = df["category_id"].map(lambda c: category_name_for(c, category_overrides) if pd.notna(c) else None)
    df["category_name"] = df["category_name"].where(df["category_name"].notna(), names)
    unknown_cat = df["category_id"].notna() & df["category_name"].isna()
    if unknown_cat.any():
        df.loc[unknown_cat, "category_name"] = "Category " + df.loc[unknown_cat, "category_id"].astype(str)
        log(LogEntry("category", "warning",
                     f"{int(unknown_cat.sum())} rows have category IDs without a known name; labelled 'Category <id>'",
                     int(unknown_cat.sum())))
    no_cat = df["category_id"].isna()
    if no_cat.any():
        log(LogEntry("category", "warning", f"{int(no_cat.sum())} rows have no category (kept, shown as 'Unknown')",
                     int(no_cat.sum())))

    # --- tags, duration, source
    df["tags"] = df["tags"].map(normalize_tags)
    df["video_duration"] = df["video_duration"].map(parse_duration_seconds).astype("float64")
    df["source_type"] = df["source_type"].astype("string").fillna(source_type).str.lower()

    # --- removals (each with a reason)
    reasons: list[tuple[str, pd.Series]] = [
        ("missing_video_id", df["video_id"].isna()),
        ("missing_title", df["title"].isna()),
        ("invalid_or_missing_trending_date", df["trending_date"].isna()),
        ("missing_or_invalid_country", df["country"].isna()),
        ("missing_or_invalid_views", df["views"].isna()),
    ]
    keep = pd.Series(True, index=df.index)
    for reason, mask in reasons:
        newly = mask.fillna(True).astype(bool) & keep
        if newly.any():
            res.removed_by_reason[reason] = int(newly.sum())
            log(LogEntry("validation", "warning", f"Removed {int(newly.sum())} rows: {reason.replace('_', ' ')}",
                         int(newly.sum())))
        keep &= ~newly
    df = df[keep]
    modified = modified[keep]

    # --- duplicates: same video, country and trending date -> keep highest views
    before = len(df)
    df = df.assign(_mod=modified).sort_values(["video_id", "country", "trending_date", "views"])
    df = df.drop_duplicates(subset=["video_id", "country", "trending_date", "source_type"], keep="last")
    dups = before - len(df)
    if dups:
        res.removed_by_reason["duplicate_snapshot"] = dups
        log(LogEntry("duplicates", "warning",
                     f"Removed {dups} duplicate snapshots (same video, country, trending date); kept the row with most views",
                     dups))

    # --- sanity warnings (kept, not changed)
    likes_gt = (df["likes"] > df["views"]).sum()
    if likes_gt:
        log(LogEntry("validation", "warning", f"{int(likes_gt)} rows have more likes than views (kept as reported)",
                     int(likes_gt)))
    miss_eng = (df["likes"].isna() | df["comments"].isna()).sum()
    if miss_eng:
        log(LogEntry("validation", "info",
                     f"{int(miss_eng)} rows lack likes or comments (e.g. disabled); kept, treated as 0 in engagement", int(miss_eng)))

    res.rows_modified = int(df["_mod"].sum())
    df = df.drop(columns="_mod").reset_index(drop=True)
    res.frame = df
    res.rows_retained = len(df)
    res.rows_removed = res.rows_in - res.rows_retained
    log(LogEntry("summary", "info",
                 f"{res.rows_in} rows in → {res.rows_retained} retained, {res.rows_removed} removed, "
                 f"{res.rows_modified} modified", res.rows_retained))
    return res


def cleaned_to_csv(df: pd.DataFrame) -> bytes:
    out = df.copy()
    for c in ["published_at", "collected_at"]:
        out[c] = out[c].map(lambda t: t.isoformat() if pd.notna(t) else "")
    out["trending_date"] = out["trending_date"].dt.strftime("%Y-%m-%d")
    return out.to_csv(index=False).encode("utf-8")
