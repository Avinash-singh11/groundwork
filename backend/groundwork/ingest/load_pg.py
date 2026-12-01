"""Load documents, chunks and vector indexes into Postgres + pgvector (the Oracle VM database).

Steps, run in this order:
  docs   : all 511,962 documents from the dataset Parquet  -> table docs
  chunks : Kaggle output part-*.parquet (text + embedding)  -> table chunks_<strategy>
  index  : HNSW vector index + doc_row index on chunks_<strategy>
  bm25   : BM25 full-text index on docs (pg_search), for hybrid search (R3); needs only the docs step

Uses COPY (Postgres bulk load), far faster than row-by-row INSERT. Each step refuses to run twice
(it checks the table is empty first), so a mistake can't load duplicate rows.

Connection: POSTGRES_PASSWORD from the environment (infra/.env); user, db, host and port default to the
values in infra/docker-compose.yml.

Usage (on the VM, inside a python container, see docs/command-cheatsheet.md):
  python backend/groundwork/ingest/load_pg.py docs --docs data/test.parquet
  python backend/groundwork/ingest/load_pg.py chunks --strategy fixed --dir data/chunks-fixed
  python backend/groundwork/ingest/load_pg.py index --strategy fixed
  python backend/groundwork/ingest/load_pg.py index --strategy fixed --ef-construction 200 --rebuild
  python backend/groundwork/ingest/load_pg.py bm25
"""
import argparse
import glob
import os
import sys
import time
from pathlib import Path

import pyarrow.parquet as pq
import psycopg
from pgvector.psycopg import register_vector

sys.path.insert(0, str(Path(__file__).parent))
from chunk import normalize  # noqa: E402  (same text cleaning the chunker used)

DIM = 384
DOC_COLS = ["doc_id", "source_type", "title", "content"]
CHUNK_COLS = ["chunk_id", "doc_row", "chunk_index", "section", "text", "n_tokens", "embedding"]


def pg_text(s: str | None) -> str:
    """Postgres text can't hold NUL (0x00) bytes; 37 dataset docs contain one. Removed from docs AND chunks
    alike, so chunk text is still an exact substring of its document."""
    return (s or "").replace("\x00", "")


def connect() -> psycopg.Connection:
    pw = os.environ.get("POSTGRES_PASSWORD")
    if not pw:
        raise SystemExit("POSTGRES_PASSWORD is not set (pass --env-file infra/.env to docker run).")
    return psycopg.connect(
        host=os.environ.get("POSTGRES_HOST", "127.0.0.1"),
        port=int(os.environ.get("POSTGRES_PORT", "5432")),
        user=os.environ.get("POSTGRES_USER", "groundwork"),
        dbname=os.environ.get("POSTGRES_DB", "groundwork"),
        password=pw,
    )


def require_empty(conn: psycopg.Connection, table: str) -> None:
    n = conn.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    if n:
        raise SystemExit(f"{table} already has {n:,} rows. Refusing to load again "
                         f"(to reload: TRUNCATE {table} CASCADE, then run this step again).")


def load_docs(path: str, limit: int) -> None:
    pf = pq.ParquetFile(path)
    total = limit or pf.metadata.num_rows
    t0, row = time.perf_counter(), 0
    with connect() as conn:
        require_empty(conn, "docs")
        with conn.cursor() as cur, cur.copy(
                "COPY docs (doc_row, doc_id, source_type, title, content) FROM STDIN") as copy:
            for batch in pf.iter_batches(batch_size=5_000, columns=DOC_COLS):
                for doc_id, src, title, content in zip(*(batch.column(i).to_pylist() for i in range(4))):
                    if row >= total:
                        break
                    copy.write_row((row, doc_id, src, pg_text(title), pg_text(normalize(content))))
                    row += 1
                print(f"docs: {row:,}/{total:,} rows, {time.perf_counter() - t0:.0f}s", flush=True)
                if row >= total:
                    break
        conn.execute("ANALYZE docs")
    print(f"docs: done, {row:,} rows in {time.perf_counter() - t0:.0f}s")


def load_chunks(strategy: str, folder: str, limit: int) -> None:
    table = f"chunks_{strategy}"
    files = sorted(glob.glob(os.path.join(folder, "part-*.parquet")))
    if not files:
        raise SystemExit(f"no part-*.parquet files in {folder}")
    t0, n = time.perf_counter(), 0
    with connect() as conn:
        register_vector(conn)
        require_empty(conn, table)
        with conn.cursor() as cur, cur.copy(
                f"COPY {table} ({', '.join(CHUNK_COLS)}) FROM STDIN WITH (FORMAT BINARY)") as copy:
            copy.set_types(["text", "int4", "int4", "text", "text", "int4", "vector"])
            for f in files:
                for batch in pq.ParquetFile(f).iter_batches(batch_size=20_000, columns=CHUNK_COLS):
                    cols = [batch.column(i).to_pylist() for i in range(6)]
                    cols[3] = [pg_text(s) for s in cols[3]]  # section
                    cols[4] = [pg_text(s) for s in cols[4]]  # text
                    vecs = batch.column(6).flatten().to_numpy().reshape(-1, DIM)
                    for i in range(len(vecs)):
                        if limit and n >= limit:
                            break
                        copy.write_row([c[i] for c in cols] + [vecs[i]])
                        n += 1
                    print(f"{table}: {n:,} rows, {time.perf_counter() - t0:.0f}s ({Path(f).name})", flush=True)
                    if limit and n >= limit:
                        break
                if limit and n >= limit:
                    break
        conn.execute(f"ANALYZE {table}")
    print(f"{table}: done, {n:,} rows in {time.perf_counter() - t0:.0f}s")


def build_index(strategy: str, m: int, ef_construction: int, rebuild: bool) -> None:
    table = f"chunks_{strategy}"
    with connect() as conn:
        conn.autocommit = True
        t0 = time.perf_counter()
        conn.execute(f"CREATE INDEX IF NOT EXISTS {table}_doc_row_idx ON {table} (doc_row)")
        print(f"{table}: doc_row index in {time.perf_counter() - t0:.0f}s", flush=True)
        if rebuild:  # drop the old vector index so it can be built again with new settings
            conn.execute(f"DROP INDEX IF EXISTS {table}_embedding_hnsw")
            print(f"{table}: dropped old HNSW index", flush=True)
        # HNSW = a graph over the vectors; a search walks the graph instead of comparing with all rows.
        # m = links per node, ef_construction = how hard the build searches for good links. pgvector's defaults
        # (16, 64) left some chunks unreachable on this data, so R1 measured a stronger build (see decisions.md).
        t0 = time.perf_counter()
        conn.execute(f"CREATE INDEX IF NOT EXISTS {table}_embedding_hnsw ON {table} USING hnsw "
                     f"(embedding vector_cosine_ops) WITH (m = {m}, ef_construction = {ef_construction})")
        secs = time.perf_counter() - t0
        size = conn.execute(f"SELECT pg_size_pretty(pg_relation_size('{table}_embedding_hnsw'))").fetchone()[0]
        print(f"{table}: HNSW index (m={m}, ef_construction={ef_construction}) in {secs:.0f}s, size {size}")


def build_bm25(rebuild: bool) -> None:
    """BM25 full-text index on docs (title + content), the keyword half of hybrid search (R3).
    Mirrors the R0 SQLite index: same two fields, words lowercased and English-stemmed, no stopwords removed
    in the index (the query side drops them, as R0 does). pnorms=true stores per-document lengths in a form
    that makes "top k by BM25 score" queries faster (ParadeDB docs, 0.26+).
    Day 8: source_type is in the index too, as a literal (exact-match, not tokenized) field, so the agent's
    per-source tools can filter inside the index (`source_type IN (...)` is pushed down). BM25 statistics are kept
    per field, so title/content scores stay as before (check: an R3 query gives the same top 10 after the rebuild)."""
    with connect() as conn:
        conn.autocommit = True
        conn.execute("CREATE EXTENSION IF NOT EXISTS pg_search")
        if rebuild:
            conn.execute("DROP INDEX IF EXISTS docs_bm25")
            print("docs: dropped old BM25 index", flush=True)
        t0 = time.perf_counter()
        conn.execute(
            "CREATE INDEX IF NOT EXISTS docs_bm25 ON docs USING bm25 (doc_row, "
            "(title::pdb.simple('stemmer=english')), "
            "(content::pdb.simple('stemmer=english', 'pnorms=true')), "
            "(source_type::pdb.literal))")
        secs = time.perf_counter() - t0
        size = conn.execute("SELECT pg_size_pretty(pg_relation_size('docs_bm25'))").fetchone()[0]
        print(f"docs: BM25 index in {secs:.0f}s, size {size}")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("step", choices=["docs", "chunks", "index", "bm25"])
    ap.add_argument("--docs", default="data/test.parquet", help="dataset documents Parquet (docs step)")
    ap.add_argument("--strategy", choices=["fixed", "source"], default="fixed")
    ap.add_argument("--dir", default="", help="folder with Kaggle part-*.parquet files (chunks step)")
    ap.add_argument("--limit", type=int, default=0, help="load only the first N rows (testing)")
    ap.add_argument("--m", type=int, default=16, help="index step: HNSW links per node")
    ap.add_argument("--ef-construction", type=int, default=64, help="index step: HNSW build search width")
    ap.add_argument("--rebuild", action="store_true", help="index/bm25 step: drop the existing index first")
    args = ap.parse_args()
    if args.step == "docs":
        load_docs(args.docs, args.limit)
    elif args.step == "chunks":
        load_chunks(args.strategy, args.dir or f"data/chunks-{args.strategy}", args.limit)
    elif args.step == "bm25":
        build_bm25(args.rebuild)
    else:
        build_index(args.strategy, args.m, args.ef_construction, args.rebuild)


if __name__ == "__main__":
    main()
