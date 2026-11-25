-- Groundwork schema. Postgres runs this once, when the data volume is empty (first `docker compose up`).

CREATE EXTENSION IF NOT EXISTS vector;
-- BM25 full-text search (ParadeDB). An existing database gets it from `load_pg.py bm25` instead.
CREATE EXTENSION IF NOT EXISTS pg_search;

-- One row per dataset document. doc_row = the row number in the dataset Parquet file. It is the real key:
-- doc_id is not unique (the dataset reuses 4 ids for 2 different docs each).
-- content is stored after chunk.normalize() (escaped "\n" turned into real newlines), so a quote taken from
-- a chunk can always be found again in its document.
CREATE TABLE docs (
    doc_row     INTEGER PRIMARY KEY,
    doc_id      TEXT NOT NULL,
    source_type TEXT NOT NULL,
    title       TEXT NOT NULL,
    content     TEXT NOT NULL
);
CREATE INDEX docs_doc_id_idx ON docs (doc_id);

-- One table per chunking strategy, so R1 (fixed) and R2 (source-aware) live side by side and can be compared.
-- embedding = bge-small-en-v1.5, 384 numbers, normalised to length 1.
-- The HNSW vector index is built by the loader after the bulk load (building it on an empty table and then
-- inserting 2M rows would be much slower).
CREATE TABLE chunks_fixed (
    chunk_id    TEXT PRIMARY KEY,              -- "<doc_row>-<chunk_index>"
    doc_row     INTEGER NOT NULL REFERENCES docs (doc_row),
    chunk_index INTEGER NOT NULL,
    section     TEXT NOT NULL,
    text        TEXT NOT NULL,
    n_tokens    INTEGER NOT NULL,
    embedding   vector(384) NOT NULL
);
CREATE TABLE chunks_source (LIKE chunks_fixed INCLUDING ALL);
ALTER TABLE chunks_source ADD FOREIGN KEY (doc_row) REFERENCES docs (doc_row);
