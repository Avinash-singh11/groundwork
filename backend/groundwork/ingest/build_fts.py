"""Build the keyword (BM25) index over EnterpriseRAG-Bench with SQLite FTS5.

Documents are streamed from Parquet in batches, so memory stays low on a laptop.
Output: data/index/keyword.sqlite (git-ignored; rebuilt from the public dataset).

Usage: python backend/groundwork/ingest/build_fts.py [--limit N] [--out PATH]
"""
import argparse
import sqlite3
import time
from pathlib import Path

import pyarrow.parquet as pq

DOCS = Path("data/EnterpriseRAG-Bench/data/documents/test.parquet")
BATCH = 5_000

SCHEMA = """
CREATE TABLE docs (
    rowid       INTEGER PRIMARY KEY,
    doc_id      TEXT NOT NULL,  -- not UNIQUE: the dataset reuses 4 ids for 2 different docs each
    source_type TEXT NOT NULL,
    title       TEXT NOT NULL,
    content     TEXT NOT NULL
);
CREATE VIRTUAL TABLE docs_fts USING fts5(
    title, content,
    content='docs', content_rowid='rowid',
    tokenize='porter unicode61'
);
"""


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--limit", type=int, default=0, help="index only the first N docs (testing)")
    ap.add_argument("--out", default="data/index/keyword.sqlite")
    args = ap.parse_args()
    out = Path(args.out)

    if out.exists():
        raise SystemExit(f"{out} exists. Delete it to rebuild.")
    out.parent.mkdir(parents=True, exist_ok=True)

    db = sqlite3.connect(out)
    db.execute("PRAGMA journal_mode=OFF")
    db.execute("PRAGMA synchronous=OFF")
    db.executescript(SCHEMA)

    pf = pq.ParquetFile(DOCS)
    total = args.limit or pf.metadata.num_rows
    t0, n = time.perf_counter(), 0
    for batch in pf.iter_batches(batch_size=BATCH, columns=["doc_id", "source_type", "title", "content"]):
        cols = [batch.column(i).to_pylist() for i in range(4)]
        rows = [(a, b, c or "", d or "") for a, b, c, d in zip(*cols)]
        if args.limit:
            rows = rows[: args.limit - n]
        db.executemany("INSERT INTO docs(doc_id, source_type, title, content) VALUES (?,?,?,?)", rows)
        n += len(rows)
        if n % 50_000 < BATCH or n >= total:
            print(f"inserted {n:,}/{total:,} ({time.perf_counter() - t0:.0f}s)", flush=True)
        if args.limit and n >= args.limit:
            break
    db.commit()
    db.execute("CREATE INDEX docs_doc_id ON docs(doc_id)")  # after the load: faster than indexing per insert
    db.commit()

    print("building FTS5 index...", flush=True)
    t1 = time.perf_counter()
    db.execute("INSERT INTO docs_fts(docs_fts) VALUES('rebuild')")
    db.commit()
    print(f"FTS5 rebuild: {time.perf_counter() - t1:.0f}s", flush=True)
    db.execute("INSERT INTO docs_fts(docs_fts) VALUES('optimize')")
    db.commit()
    db.close()
    print(f"done: {n:,} docs -> {out} ({out.stat().st_size / 1e9:.2f} GB) in {time.perf_counter() - t0:.0f}s")


if __name__ == "__main__":
    main()
