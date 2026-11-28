"""File import workflow: store original -> preview/detect -> clean -> persist -> sentiment."""
from __future__ import annotations

import json
import re
import uuid
from pathlib import Path

from ..core import cleaning
from ..core.reference import is_valid_country_code, parse_category_json
from ..core.schema_map import country_from_filename, detect_columns
from ..db.adapter import Database
from . import repository as repo

ALLOWED_EXT = {".csv", ".tsv", ".txt", ".xlsx", ".xlsm", ".xls"}
_SAFE = re.compile(r"[^A-Za-z0-9._-]+")


def safe_filename(name: str) -> str:
    base = Path(name or "upload").name
    base = _SAFE.sub("_", base)[:120]
    return base or "upload"


def validate_upload(filename: str, size: int, max_bytes: int) -> None:
    ext = Path(filename).suffix.lower()
    if ext not in ALLOWED_EXT:
        raise ValueError(f"File type {ext or '(none)'} is not allowed. Upload CSV, TSV or Excel.")
    if size == 0:
        raise ValueError("The uploaded file is empty.")
    if size > max_bytes:
        raise ValueError(f"File is {size / 1e6:.1f} MB; the limit is {max_bytes / 1e6:.0f} MB.")


def store_original(storage_dir: Path, data: bytes, filename: str) -> Path:
    """Write the untouched upload to its own directory; returned path is never modified."""
    d = storage_dir / "originals" / uuid.uuid4().hex
    d.mkdir(parents=True, exist_ok=True)
    p = d / safe_filename(filename)
    p.write_bytes(data)
    p.chmod(0o444)
    return p


def preview(data: bytes, filename: str, rows: int = 15) -> dict:
    rr = cleaning.read_tabular(data, filename)
    det = detect_columns(list(rr.frame.columns))
    hint = country_from_filename(filename)
    return {
        "filename": filename, "file_type": rr.file_type, "encoding": rr.encoding,
        "row_count": int(len(rr.frame)), "columns": list(rr.frame.columns),
        "detection": det.to_dict(), "country_hint": hint,
        "needs_country": "country" not in det.mapping and not hint,
        "preview": rr.frame.head(rows).to_dict(orient="records"),
    }


def run_import(db: Database, *, data: bytes, filename: str, storage_dir: Path, source_type: str = "upload",
               mapping: dict | None = None, country_hint: str | None = None,
               category_json: bytes | None = None, original_path: Path | None = None,
               import_id: int | None = None) -> dict:
    storage_dir = Path(storage_dir)
    original_path = original_path or store_original(storage_dir, data, filename)
    rr = cleaning.read_tabular(data, filename)
    hint = (country_hint or country_from_filename(filename) or "").upper() or None
    if hint and not is_valid_country_code(hint):
        raise ValueError(f"Invalid country code {hint!r}; use ISO 3166-1 alpha-2 such as US, GB, IN.")
    if import_id is None:
        import_id = repo.create_import(db, filename=filename, source_type=source_type, file_type=rr.file_type,
                                       encoding=rr.encoding, country_hint=hint, original_path=str(original_path))
    try:
        if mapping is None:
            det = detect_columns(list(rr.frame.columns))
            mapping = det.mapping
            if det.missing_required:
                raise ValueError("Required columns not found: " + ", ".join(det.missing_required)
                                 + ". Map them manually in the column mapping step.")
        overrides = parse_category_json(category_json) if category_json else None
        res = cleaning.clean_dataframe(rr.frame, mapping, source_type=source_type, country_hint=hint,
                                       category_overrides=overrides)
        counts = repo.persist_clean_frame(db, res.frame, import_id=import_id)
        cleaned_dir = storage_dir / "cleaned"
        cleaned_dir.mkdir(parents=True, exist_ok=True)
        cleaned_path = cleaned_dir / f"import_{import_id}_cleaned.csv"
        cleaned_path.write_bytes(cleaning.cleaned_to_csv(res.frame))
        sent_info = repo.run_sentiment(db)
        res.log.append(cleaning.LogEntry("sentiment", "info",
                                         f"Classified {sent_info['classified']} new titles with {sent_info['model']}"
                                         + (f" ({sent_info.get('unsupported_language', 0)} in unsupported languages "
                                            "left unclassified)" if sent_info.get("unsupported_language") else ""),
                                         sent_info["classified"]))
        repo.write_logs(db, res.log, import_id=import_id)
        repo.finish_import(db, import_id, status="completed", summary=res.summary(), mapping=mapping,
                           cleaned_path=str(cleaned_path))
        return {"import_id": import_id, "status": "completed", **res.summary(), **counts,
                "sentiment": sent_info, "log": [e.to_dict() for e in res.log]}
    except Exception as e:  # recorded, then re-raised for the API layer
        repo.write_logs(db, [cleaning.LogEntry("error", "error", str(e))], import_id=import_id)
        repo.finish_import(db, import_id, status="failed", mapping=mapping, error=str(e))
        raise


def parse_mapping(raw: str | None) -> dict | None:
    if not raw:
        return None
    m = json.loads(raw)
    if not isinstance(m, dict) or not all(isinstance(k, str) and isinstance(v, str) for k, v in m.items()):
        raise ValueError("column_mapping must be a JSON object of canonical_field -> source_column")
    return {k: v for k, v in m.items() if v}
