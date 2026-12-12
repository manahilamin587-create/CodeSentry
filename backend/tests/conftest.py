"""Keep every test away from the real codesentry.db and the real audit chain."""
import pytest

from app.audit import chain, store


@pytest.fixture(autouse=True)
def isolated_audit(tmp_path, monkeypatch):
    monkeypatch.setattr(store, "DB_PATH", tmp_path / "audit_test.db")
    monkeypatch.delenv("CHAIN_URL", raising=False)
    monkeypatch.delenv("CONTRACT_ADDRESS", raising=False)
    monkeypatch.setenv("CODESENTRY_SIGNING_KEY", "test-key")
    store.init_audit_table()
    chain.reset()
    chain.set_enabled(True)
    yield
    chain.set_enabled(True)
    chain.reset()