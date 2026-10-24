"""Bounded, thread-safe cache of computed studies, keyed by their inputs.

Frontends that browse results interactively (the Hops component's `Select`
input) must never return a different study's results. So a study is
identified by a SIGNATURE of everything the computation depends on — design
geometry, diagonals, reference geometry, units, supports and settings — and
a lookup either finds exactly that study or reports a miss. Stale results
cannot be returned by construction: changed inputs give a different key.

Output-only choices (the candidate shown, the bundle folder) are not part
of the signature, so changing them browses without recomputing.

The cache is a bounded LRU store. Simultaneous requests for the same
signature compute once; the others wait for that result. Different
signatures compute concurrently.
"""
from __future__ import annotations

import hashlib
import json
import threading
from collections import OrderedDict
from typing import Callable, Optional, Sequence

import numpy as np

DEFAULT_MAX_STUDIES = 8


def _canonical_settings(settings) -> str:
    """Settings as canonical JSON. An empty value means no overrides;
    invalid JSON is an error, so a typo is never silently ignored."""
    if settings is None or (isinstance(settings, str) and not settings.strip()):
        return "{}"
    obj = json.loads(settings) if isinstance(settings, str) else settings
    if not isinstance(obj, dict):
        raise ValueError("settings must be a JSON object")
    return json.dumps(obj, sort_keys=True, separators=(",", ":"))


def study_signature(V, faces, diagonal_lines: Sequence = (), reference=None,
                    units: str = "mm", support_points: Sequence = (), settings=None) -> str:
    """SHA-256 over every input the computation depends on."""
    h = hashlib.sha256()

    def add(tag: str, arr):
        a = np.ascontiguousarray(np.asarray(arr, dtype=float))
        h.update(tag.encode())
        h.update(str(a.shape).encode())
        h.update(a.tobytes())

    add("V", V)
    h.update(b"F")
    h.update(json.dumps([[int(i) for i in f] for f in faces]).encode())
    add("D", np.asarray(diagonal_lines, float).reshape(-1, 6) if len(diagonal_lines) else np.zeros((0, 6)))
    if reference is None:
        h.update(b"REF:none")
    else:
        rV, rF = reference
        add("RV", rV)
        h.update(b"RF")
        h.update(json.dumps([[int(i) for i in f] for f in rF]).encode())
    h.update(b"U" + str(units).strip().lower().encode())
    add("S", np.asarray(support_points, float).reshape(-1, 3) if len(support_points) else np.zeros((0, 3)))
    h.update(b"J" + _canonical_settings(settings).encode())
    # verdict semantics: bump when gating changes so a saved bundle with an older
    # verdict is never "reused" for the same inputs (2: REPAIR_D3_D4.md, undeclared
    # deviation limits block recommendation)
    h.update(b"G" + str(GATE_SEMANTICS).encode())
    return h.hexdigest()


GATE_SEMANTICS = 2


class StudyCache:
    def __init__(self, max_studies: int = DEFAULT_MAX_STUDIES):
        if max_studies < 1:
            raise ValueError("max_studies must be at least 1")
        self.max_studies = int(max_studies)
        self._store: "OrderedDict[str, object]" = OrderedDict()
        self._inflight: dict = {}
        self._lock = threading.Lock()
        self.computations = 0          # number of compute() calls actually run

    def get(self, key: str):
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
                return self._store[key]
            return None

    def __len__(self):
        with self._lock:
            return len(self._store)

    def get_or_compute(self, key: str, compute: Callable[[], object], force: bool = False):
        """Return the cached study for `key`, computing it if absent (or if
        `force`). Concurrent callers with the same key share one computation."""
        while True:
            with self._lock:
                if not force and key in self._store:
                    self._store.move_to_end(key)
                    return self._store[key]
                event = self._inflight.get(key)
                if event is None:
                    event = threading.Event()
                    self._inflight[key] = event
                    owner = True
                else:
                    owner = False
            if owner:
                break
            event.wait()
            force = False           # another request just computed it
        try:
            value = compute()
            with self._lock:
                self.computations += 1
                self._store[key] = value
                self._store.move_to_end(key)
                while len(self._store) > self.max_studies:
                    self._store.popitem(last=False)
            return value
        finally:
            with self._lock:
                self._inflight.pop(key, None)
            event.set()
