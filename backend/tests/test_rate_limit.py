import pytest
from fastapi import HTTPException

from app.middleware.rate_limit import _request_log, _prune_stale_clients, _ensure_client_capacity


def test_prune_removes_expired_client_and_timestamps():
    _request_log.clear()
    _request_log["expired"] = [1.0, 2.0]
    _request_log["active"] = [99.0, 105.0]
    _prune_stale_clients(110.0)
    assert "expired" not in _request_log
    assert _request_log["active"] == [99.0, 105.0]


def test_capacity_rejects_new_client_but_preserves_existing(monkeypatch):
    _request_log.clear()
    monkeypatch.setattr("app.middleware.rate_limit.MAX_TRACKED_IPS", 2)
    _request_log["one"] = [10.0]
    _request_log["two"] = [20.0]
    _ensure_client_capacity("one")
    with pytest.raises(HTTPException) as error:
        _ensure_client_capacity("three")
    assert error.value.status_code == 503
    assert set(_request_log) == {"one", "two"}
