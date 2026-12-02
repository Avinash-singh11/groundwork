"""Semantic cache (R7): a question that means the same as one answered before gets the stored answer at once.

"Semantic" = matched by meaning, not by exact text: each question's bge-small embedding (the same 384-number vector
the hybrid search already computes, so the lookup costs no extra model call) is compared with the cached questions'
vectors by cosine similarity (vectors are normalised, so a dot product). The best match at or above THRESHOLD is a hit.

Storage: Redis (compose service `redis`, not reachable from outside the VM), per namespace:
  {prefix}:{ns}:vecs   hash  entry id -> float32 vector bytes
  {prefix}:{ns}:items  hash  entry id -> JSON {question, payload, stored_at}
  {prefix}:{ns}:order  zset  entry id -> stored time (oldest removed first past MAX_ENTRIES)
  {prefix}:{ns}:ver    int   bumped on every store
The namespace holds the git commit, pipeline and answer model, so a deploy or another model never gets an old
answer. All keys expire TTL_S after the last store.

Lookups read the vectors from a copy kept in this process and reload it only when `ver` changed: one small Redis
read per question instead of every vector (the API runs one worker process, so the copy is never stale for long).
"""
import hashlib
import json
import re
import threading
import time
from dataclasses import dataclass
from typing import Any

import numpy as np

# evals/cache_check.py on the VM, 2026-12-02 (results/cache-check-threshold__20261202-153439): the two most similar
# DIFFERENT dev questions score 0.776; rewordings of a question (30, by the generator model) hit 70% at 0.95,
# 80% at 0.92, 90% at 0.90, with no false hit at any of those. 0.92 keeps a wide margin above 0.776.
THRESHOLD = 0.92
NUMBER = re.compile(r"\d[\d.,:%/-]*")
MAX_ENTRIES = 2_000
TTL_S = 7 * 24 * 3600
DIM = 384  # bge-small-en-v1.5


@dataclass
class Hit:
    question: str  # the cached question that matched
    similarity: float
    payload: dict  # what the pipeline stored: sources, answer, document ids...
    stored_at: float


class SemanticCache:
    def __init__(self, redis: Any, threshold: float = THRESHOLD, prefix: str = "gw:cache",
                 max_entries: int = MAX_ENTRIES, ttl_s: int = TTL_S) -> None:
        self.r, self.threshold, self.prefix = redis, threshold, prefix
        self.max_entries, self.ttl_s = max_entries, ttl_s
        self._local: dict[str, tuple[int, list[str], np.ndarray]] = {}  # ns -> (ver, ids, matrix)
        self._lock = threading.Lock()

    def _key(self, ns: str, part: str) -> str:
        return f"{self.prefix}:{ns}:{part}"

    def _vectors(self, ns: str) -> tuple[list[str], np.ndarray]:
        ver = int(self.r.get(self._key(ns, "ver")) or 0)
        with self._lock:
            cached = self._local.get(ns)
            if cached and cached[0] == ver:
                return cached[1], cached[2]
        raw = self.r.hgetall(self._key(ns, "vecs"))
        ids = [k.decode() if isinstance(k, bytes) else k for k in raw]
        mat = (np.stack([np.frombuffer(v, dtype=np.float32) for v in raw.values()])
               if raw else np.zeros((0, DIM), dtype=np.float32))
        with self._lock:
            self._local[ns] = (ver, ids, mat)
        return ids, mat

    def best(self, ns: str, qvec: np.ndarray) -> tuple[str | None, float]:
        """The most similar cached entry and its similarity (None, 0.0 when the namespace is empty)."""
        ids, mat = self._vectors(ns)
        if not ids:
            return None, 0.0
        sims = mat @ np.asarray(qvec, dtype=np.float32)
        i = int(np.argmax(sims))
        return ids[i], float(sims[i])

    def lookup(self, ns: str, qvec: np.ndarray, question: str | None = None) -> tuple[Hit | None, float]:
        """(hit or None, best similarity seen). The similarity is returned on a miss too, for the trace.
        With `question`: a match also needs the same numbers in both questions (dates, quarters, versions,
        amounts): "uptime in Q2 2026?" and "uptime in Q3 2026?" embed almost the same but need different answers."""
        entry, sim = self.best(ns, qvec)
        if entry is None or sim < self.threshold:
            return None, sim
        raw = self.r.hget(self._key(ns, "items"), entry)
        if raw is None:  # removed between the two reads
            return None, sim
        item = json.loads(raw)
        if question is not None and numbers(question) != numbers(item["question"]):
            return None, sim
        return Hit(question=item["question"], similarity=sim, payload=item["payload"],
                   stored_at=item["stored_at"]), sim

    def store(self, ns: str, question: str, qvec: np.ndarray, payload: dict) -> str:
        entry = hashlib.sha1(question.strip().lower().encode()).hexdigest()[:16]
        now = time.time()
        vec = np.asarray(qvec, dtype=np.float32).tobytes()
        keys = [self._key(ns, p) for p in ("vecs", "items", "order", "ver")]
        p = self.r.pipeline()
        p.hset(keys[0], entry, vec)
        p.hset(keys[1], entry, json.dumps({"question": question, "payload": payload, "stored_at": now}))
        p.zadd(keys[2], {entry: now})
        p.incr(keys[3])
        for k in keys:
            p.expire(k, self.ttl_s)
        p.execute()
        extra = self.r.zcard(keys[2]) - self.max_entries
        if extra > 0:  # forget the oldest entries
            old = self.r.zrange(keys[2], 0, extra - 1)
            p = self.r.pipeline()
            p.hdel(keys[0], *old)
            p.hdel(keys[1], *old)
            p.zrem(keys[2], *old)
            p.incr(keys[3])
            p.execute()
        return entry


def numbers(text: str) -> set[str]:
    return {n.rstrip(".,:-/") for n in NUMBER.findall(text)}


def namespace(commit: str, pipeline: str, answerer: str) -> str:
    return f"{commit}:{pipeline}:{answerer}"
