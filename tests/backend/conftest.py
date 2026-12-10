import pytest
from fastapi.testclient import TestClient

from backend.app import create_app
from helpers import pattern_command


@pytest.fixture
def client(tmp_path):
    """The real app (Worker + ffmpeg), with cameras reading a test pattern instead of RTSP."""
    with TestClient(create_app(tmp_path / "cameras.db", command=pattern_command)) as c:
        yield c
