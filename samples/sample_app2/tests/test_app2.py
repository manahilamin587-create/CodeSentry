import pytest

pytest.importorskip("flask")
pytest.importorskip("yaml")

from app import app


def test_hash_endpoint_returns_hex_digest():
    res = app.test_client().get("/hash?pw=secret")
    assert res.status_code == 200
    assert len(res.get_data(as_text=True)) in (32, 64)  # md5 now, sha256 after a fix
