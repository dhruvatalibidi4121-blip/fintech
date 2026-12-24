"""OS concepts used by the Network Coverage module."""

from __future__ import annotations

import heapq
import threading
import time
from collections import OrderedDict, deque
from collections.abc import Callable, Iterable
from concurrent.futures import ThreadPoolExecutor
from typing import Any


class LRUCache:
    """Least-recently-used cache, like LRU page replacement.

    When full, it evicts the entry that has gone unused the longest. A mutex
    protects it because several requests can use it at once.
    """

    def __init__(self, capacity: int, ttl_seconds: float):
        self.capacity = capacity
        self.ttl = ttl_seconds
        self.hits = 0
        self.misses = 0
        self._items: OrderedDict[Any, tuple[float, Any]] = OrderedDict()
        self._lock = threading.Lock()

    def get(self, key: Any) -> Any | None:
        with self._lock:
            item = self._items.get(key)
            if item is None or item[0] < time.monotonic():
                self._items.pop(key, None)
                self.misses += 1
                return None
            self._items.move_to_end(key)
            self.hits += 1
            return item[1]

    def put(self, key: Any, value: Any) -> None:
        with self._lock:
            self._items[key] = (time.monotonic() + self.ttl, value)
            self._items.move_to_end(key)
            while len(self._items) > self.capacity:
                self._items.popitem(last=False)

    def stats(self) -> dict:
        with self._lock:
            return {
                "hits": self.hits,
                "misses": self.misses,
                "stored": len(self._items),
                "capacity": self.capacity,
            }


class Gate:
    """Counting semaphore that also records how many threads were inside."""

    def __init__(self, limit: int):
        self.limit = limit
        self.peak = 0
        self._inside = 0
        self._semaphore = threading.Semaphore(limit)
        self._lock = threading.Lock()

    def __enter__(self) -> "Gate":
        self._semaphore.acquire()  # wait()
        with self._lock:
            self._inside += 1
            self.peak = max(self.peak, self._inside)
        return self

    def __exit__(self, *_exc) -> None:
        with self._lock:
            self._inside -= 1
        self._semaphore.release()  # signal()


class Totals:
    """Shared totals updated by many threads. The mutex guards the critical
    section: without it two threads could read the same old value and one
    update would be lost (a race condition)."""

    def __init__(self) -> None:
        self.values: dict[str, float] = {}
        self.updates = 0
        self._lock = threading.Lock()

    def add(self, **amounts: float) -> None:
        with self._lock:
            for name, amount in amounts.items():
                self.values[name] = self.values.get(name, 0.0) + amount
            self.updates += 1


def run_threads(work: Callable[[Any], Any], items: Iterable[Any], workers: int) -> tuple[list, int]:
    """Run work(item) on a thread pool. Returns (results in order, threads used)."""
    used: set[int] = set()

    def tracked(item: Any) -> Any:
        used.add(threading.get_ident())
        return work(item)

    with ThreadPoolExecutor(max_workers=workers, thread_name_prefix="tower") as pool:
        results = list(pool.map(tracked, items))
    return results, len(used)


def _summary(jobs: list[dict], finish: dict[str, int], timeline: list[str]) -> dict:
    waits: dict[str, list[int]] = {"call": [], "data": []}
    for job in jobs:
        waits[job["kind"]].append(finish[job["name"]] - job["arrival"] - job["slots"])
    return {
        "timeline": timeline,
        "avg_wait_call": round(sum(waits["call"]) / max(1, len(waits["call"])), 2),
        "avg_wait_data": round(sum(waits["data"]) / max(1, len(waits["data"])), 2),
    }


def schedule_fcfs(jobs: list[dict]) -> dict:
    """First come, first served, with no priority. Used for comparison."""
    clock, finish, timeline = 0, {}, []
    for job in sorted(jobs, key=lambda j: j["arrival"]):
        while clock < job["arrival"]:
            timeline.append("idle")
            clock += 1
        timeline += [job["name"]] * job["slots"]
        clock += job["slots"]
        finish[job["name"]] = clock
    return _summary(jobs, finish, timeline)


def schedule_priority_rr(jobs: list[dict], quantum: int = 1) -> dict:
    """Multilevel queue: calls first by arrival (preemptive over data), then
    data users in round robin, `quantum` slots each."""
    pending = deque(sorted(jobs, key=lambda j: j["arrival"]))
    left = {j["name"]: j["slots"] for j in jobs}
    calls: list[tuple[int, str]] = []
    data: deque[str] = deque()
    finish: dict[str, int] = {}
    timeline: list[str] = []
    clock = 0

    def admit() -> None:
        while pending and pending[0]["arrival"] <= clock:
            job = pending.popleft()
            if job["kind"] == "call":
                heapq.heappush(calls, (job["arrival"], job["name"]))
            else:
                data.append(job["name"])

    while pending or calls or data:
        admit()
        if calls:
            name, turn = calls[0][1], 1
        elif data:
            name, turn = data.popleft(), quantum
        else:
            timeline.append("idle")
            clock += 1
            continue
        is_call = bool(calls)
        for _ in range(min(turn, left[name])):
            timeline.append(name)
            left[name] -= 1
            clock += 1
            admit()
            if not is_call and calls:
                break  # a call arrived, so the data user is preempted
        if left[name] == 0:
            finish[name] = clock
            if is_call:
                heapq.heappop(calls)
        elif not is_call:
            data.append(name)
    return _summary(jobs, finish, timeline)
