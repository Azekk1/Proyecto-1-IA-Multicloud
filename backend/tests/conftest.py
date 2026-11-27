import os
import sys

import pytest

BACKEND_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)


@pytest.fixture
def isolated_db(tmp_path, monkeypatch):
    """Aísla SQLite en un archivo temporal por test para no contaminar la BD de producción."""
    import adk_agents

    temp_db = str(tmp_path / "test_dermaguard.db")
    monkeypatch.setattr(adk_agents, "DB_PATH", temp_db)
    adk_agents.RECENT_TRACES.clear()
    adk_agents.init_clinical_database(temp_db)
    return temp_db
