import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))


@pytest.fixture(autouse=True)
def temp_db(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    monkeypatch.setenv("LLM_PROVIDER", "none")
    from core import auth, db
    from core import llm
    monkeypatch.setattr(llm, "RETRY_DELAY", 0)
    auth._failed.clear()
    db.init_db()
    yield
