from app.middleware.rate_limit import _request_log, _prune_stale_clients, _evict_oldest_client


def test_prune_removes_expired_client_and_timestamps():
    _request_log.clear()
    _request_log["expired"] = [1.0, 2.0]
    _request_log["active"] = [99.0, 105.0]
    _prune_stale_clients(110.0)
    assert "expired" not in _request_log
    assert _request_log["active"] == [99.0, 105.0]


def test_eviction_removes_oldest_client_bucket():
    _request_log.clear()
    _request_log["older"] = [10.0]
    _request_log["newer"] = [20.0]
    _evict_oldest_client()
    assert "older" not in _request_log
    assert "newer" in _request_log
