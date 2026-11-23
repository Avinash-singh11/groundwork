"""Pick the fixed 100-question dev slice: 20% of every question type, fixed seed.

Run once. The output file is committed and must never change afterwards,
so every daily run is comparable.

Usage: python evals/make_dev_slice.py
"""
import json
import random
from collections import defaultdict
from pathlib import Path

import pyarrow.parquet as pq

QUESTIONS = Path("data/EnterpriseRAG-Bench/data/questions/test.parquet")
OUT = Path("evals/dev_slice_100.json")
SEED = 20261120
FRACTION = 0.2


def main() -> None:
    if OUT.exists():
        raise SystemExit(f"{OUT} already exists; the dev slice is fixed. Delete it only on purpose.")
    rows = pq.read_table(QUESTIONS, columns=["question_id", "question_type"]).to_pylist()
    by_type = defaultdict(list)
    for r in rows:
        by_type[r["question_type"]].append(r["question_id"])

    rng = random.Random(SEED)
    picked, per_type = [], {}
    for qtype in sorted(by_type):
        ids = sorted(by_type[qtype])
        k = round(len(ids) * FRACTION)
        chosen = sorted(rng.sample(ids, k))
        per_type[qtype] = len(chosen)
        picked.extend(chosen)

    OUT.write_text(json.dumps({
        "seed": SEED,
        "fraction": FRACTION,
        "total": len(picked),
        "per_type": per_type,
        "question_ids": sorted(picked),
    }, indent=2))
    print(f"wrote {OUT}: {len(picked)} questions")
    for t, n in per_type.items():
        print(f"  {n:3d}  {t}")


if __name__ == "__main__":
    main()
