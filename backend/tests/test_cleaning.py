import numpy as np
import pandas as pd
import pytest

from app.core import cleaning
from app.core.schema_map import country_from_filename, detect_columns
from conftest import FIXTURES


def test_parse_count_formats():
    assert cleaning.parse_count("1,234,567") == 1234567
    assert cleaning.parse_count("1.2M") == 1_200_000
    assert cleaning.parse_count("3k") == 3000
    assert cleaning.parse_count(" 1 234 ") == 1234
    assert cleaning.parse_count("0") == 0
    for bad in ["N/A", "", "abc", "-5", None, "[none]"]:
        assert np.isnan(cleaning.parse_count(bad)), bad


def test_parse_duration():
    assert cleaning.parse_duration_seconds("PT4M13S") == 253
    assert cleaning.parse_duration_seconds("PT1H2M") == 3720
    assert cleaning.parse_duration_seconds("P1DT1S") == 86401
    assert cleaning.parse_duration_seconds("3:05") == 185
    assert cleaning.parse_duration_seconds("1:00:00") == 3600
    assert cleaning.parse_duration_seconds("42") == 42
    assert np.isnan(cleaning.parse_duration_seconds("soon"))


def test_kaggle_trending_date_is_yy_dd_mm():
    s = cleaning.parse_trending_dates(pd.Series(["17.14.11", "2026-03-01", "garbage"]))
    assert s.iloc[0] == pd.Timestamp("2017-11-14")
    assert s.iloc[1] == pd.Timestamp("2026-03-01")
    assert pd.isna(s.iloc[2])


def test_tag_normalisation():
    assert cleaning.normalize_tags('"a b"|"c"|"a b"') == "a b|c"
    assert cleaning.normalize_tags("[none]") is pd.NA
    assert cleaning.normalize_tags(["x", "y"]) == "x|y"


def test_detect_columns_messy_headers():
    raw = cleaning.read_tabular((FIXTURES / "messy_trending.csv").read_bytes(), "messy_trending.csv").frame
    det = detect_columns(list(raw.columns))
    assert det.mapping["video_id"] == "Video ID"
    assert det.mapping["views"] == "View Count"
    assert det.mapping["comments"] == "Comments"
    assert det.mapping["trending_date"] == "Trending Day"
    assert det.mapping["country"] == "Region"
    assert det.missing_required == []


def test_country_from_filename():
    assert country_from_filename("USvideos.csv") == "US"
    assert country_from_filename("IN_youtube_trending_data.csv") == "IN"
    assert country_from_filename("data/GBvideos_demo.csv") == "GB"
    assert country_from_filename("trending.csv") is None


def test_clean_messy_file_counts_every_row():
    data = (FIXTURES / "messy_trending.csv").read_bytes()
    raw = cleaning.read_tabular(data, "messy_trending.csv").frame
    raw_copy = raw.copy()
    det = detect_columns(list(raw.columns))
    res = cleaning.clean_dataframe(raw, det.mapping, source_type="upload")

    # The original frame is untouched.
    pd.testing.assert_frame_equal(raw, raw_copy)
    # Nothing silently discarded: removed + retained == input.
    assert res.rows_in == 13
    assert res.rows_retained + res.rows_removed == res.rows_in
    assert res.removed_by_reason == {
        "missing_video_id": 1, "invalid_or_missing_trending_date": 1,
        "missing_or_invalid_country": 1, "missing_or_invalid_views": 1, "duplicate_snapshot": 1,
    }
    assert res.rows_retained == 8
    df = res.frame
    # Duplicate kept the row with the most views; "1.2M" and "1,850,000" parsed.
    abc = df[df.video_id == "abc123def45"].set_index(df[df.video_id == "abc123def45"].trending_date.dt.day)
    assert abc.loc[2, "views"] == 1_850_000
    assert abc.loc[1, "views"] == 1_200_000
    assert abc.loc[1, "likes"] == 45_000
    # Lower-case country normalised; text trimmed; category name -> id.
    assert set(df.country) == {"US", "GB"}
    gb = df[df.video_id == "gb000000001"].iloc[0]
    assert gb.title == "Great football highlights"
    assert gb.category_id == 17 and gb.category_name == "Sports"
    assert pd.isna(gb.published_at)  # bad timestamp -> missing, logged
    # Zero views are valid (kept); missing likes kept as NaN.
    assert (df.video_id == "zerov000001").any()
    assert df.loc[(df.video_id == "zzz999yyy88") & (df.trending_date.dt.day == 2), "likes"].isna().all()
    messages = " ".join(e.message for e in res.log)
    assert "publish timestamps could not be parsed" in messages
    assert "duplicate" in messages


def test_cp1252_encoding_and_kaggle_format():
    data = (FIXTURES / "GBvideos_cp1252.csv").read_bytes()
    rr = cleaning.read_tabular(data, "GBvideos_cp1252.csv")
    assert rr.encoding not in ("utf-8", "utf-8-sig")
    det = detect_columns(list(rr.frame.columns))
    res = cleaning.clean_dataframe(rr.frame, det.mapping, country_hint=country_from_filename("GBvideos_cp1252.csv"))
    assert res.rows_retained == 2
    assert res.frame.title.iloc[0].startswith("Café")
    assert res.frame.trending_date.min() == pd.Timestamp("2026-03-01")
    assert set(res.frame.country) == {"GB"}


def test_unsupported_file_type():
    with pytest.raises(ValueError):
        cleaning.read_tabular(b"x", "data.json")


def test_excel_roundtrip(tmp_path):
    df = pd.DataFrame({"video_id": ["a1"], "title": ["T"], "views": ["10"], "trending_date": ["2026-01-01"],
                       "country": ["US"]})
    p = tmp_path / "x.xlsx"
    df.to_excel(p, index=False)
    rr = cleaning.read_tabular(p.read_bytes(), "x.xlsx")
    assert rr.file_type == "excel"
    res = cleaning.clean_dataframe(rr.frame, detect_columns(list(rr.frame.columns)).mapping)
    assert res.rows_retained == 1 and res.frame.views.iloc[0] == 10


def test_mapping_validation():
    raw = pd.DataFrame({"a": [1]})
    with pytest.raises(ValueError):
        cleaning.clean_dataframe(raw, {"not_a_field": "a"})
    with pytest.raises(ValueError):
        cleaning.clean_dataframe(raw, {"views": "missing_col"})
