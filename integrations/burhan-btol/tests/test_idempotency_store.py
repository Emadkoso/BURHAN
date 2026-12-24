from concurrent.futures import ThreadPoolExecutor
from threading import Barrier
from btol.idempotency_store import IdempotencyStore

def test_duplicate_is_rejected(tmp_path):
    store = IdempotencyStore(str(tmp_path / "btol.sqlite"))
    assert store.commit_once("turn-1", 1, {"v": 1}) is True
    assert store.commit_once("turn-1", 1, {"v": 2}) is False
    assert store.get("turn-1", 1) == {"v": 1}

def test_concurrent_duplicate_closures_commit_exactly_once(tmp_path):
    path = str(tmp_path / "concurrent.sqlite")
    barrier = Barrier(12)
    def attempt(i):
        store = IdempotencyStore(path)
        barrier.wait()
        return store.commit_once("same-turn", 9, {"candidate": i})
    with ThreadPoolExecutor(max_workers=12) as pool:
        results = list(pool.map(attempt, range(12)))
    assert sum(results) == 1
    assert IdempotencyStore(path).get("same-turn", 9) is not None
