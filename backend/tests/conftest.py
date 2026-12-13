import pytest
from fastapi.testclient import TestClient

from app import rebuild, refresh
from app.main import app
from tests.fixtures.made_up_source import rebuild_factors, write_source


@pytest.fixture
def source(tmp_path, monkeypatch):
    """A folder of made-up source files, and a made-up rebuild, in place of the internet."""
    folder = tmp_path / "source"
    write_source(folder)
    monkeypatch.setattr(refresh, "SOURCE_URL", folder.as_uri())
    monkeypatch.setattr(rebuild, "rebuild_factors", rebuild_factors)
    return folder


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setenv("DB_PATH", str(tmp_path / "test.db"))
    with TestClient(app) as c:
        yield c
