import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT.parent / "sample_data"))

from app.db.adapter import SqliteDatabase  # noqa: E402
from app.services import import_service as imp  # noqa: E402
from app.services import repository as repo  # noqa: E402
from app.services.analytics_service import AnalyticsService  # noqa: E402

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def db():
    d = SqliteDatabase()
    repo.seed_reference(d)
    return d


@pytest.fixture(scope="session")
def demo_files(tmp_path_factory):
    import generate_demo_data as gen

    out = tmp_path_factory.mktemp("demo")
    return gen.generate(days=21, out=out, seed=11)


@pytest.fixture
def loaded_db(db, demo_files, tmp_path):
    for f in demo_files:
        imp.run_import(db, data=f.read_bytes(), filename=f.name, storage_dir=tmp_path, source_type="demo")
    return db


@pytest.fixture
def svc(loaded_db):
    return AnalyticsService(loaded_db)
