from app.utils import cache


def test_store_result_prunes_expired_entries():
    cache._store.clear()
    cache._store["expired"] = (10.0, "old")
    cache._store["fresh"] = (100.0, "keep")
    cache._store_result("new", 200.0, "value", now=20.0)
    assert "expired" not in cache._store
    assert cache._store["fresh"] == (100.0, "keep")
    assert cache._store["new"] == (200.0, "value")


def test_store_result_evicts_earliest_expiry_when_full(monkeypatch):
    cache._store.clear()
    monkeypatch.setattr(cache, "MAX_CACHE_ENTRIES", 2)
    cache._store["first"] = (30.0, "first")
    cache._store["second"] = (50.0, "second")
    cache._store_result("third", 70.0, "third", now=20.0)
    assert "first" not in cache._store
    assert set(cache._store) == {"second", "third"}


def test_ttl_rejects_invalid_values():
    for invalid in (0, -1, True, 1.5):
        try:
            cache.ttl_cache(invalid)
        except ValueError:
            pass
        else:
            raise AssertionError(f"ttl_cache accepted {invalid!r}")
