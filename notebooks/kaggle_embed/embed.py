"""Kaggle GPU job: chunk every EnterpriseRAG-Bench document and embed every chunk.

Runs on Kaggle, uploaded with `kaggle kernels push` (see prepare.py), as a saved version or in an editor session.
  - CPU: chunk.py (attached as the private dataset "groundwork-code") splits docs on all CPU cores.
  - GPU: BAAI/bge-small-en-v1.5 embeds the chunks in fp16, vectors normalised (cosine = dot product).
Output in /kaggle/working:
  part-00000.parquet ...  every chunk row from chunk.py + `embedding` (384 float32)
  stats.json              counts, timings, GPU, library versions (real numbers for the run record)
At the end the output is also saved as the private dataset <user>/groundwork-chunks-<strategy>, because an
editor session deletes /kaggle/working when it stops. Needs the Kaggle secret KAGGLE_API_TOKEN (Add-ons > Secrets).

prepare.py rewrites the three constants below when it builds the kernel folder.
Local dry run without a GPU (tests chunking + writing only, vectors are zeros):
  set GW_FAKE_EMBED=1, then run this file with python.
"""
import glob
import json
import os
import platform
import shutil
import subprocess
import sys
import time
from multiprocessing import Pool
from pathlib import Path

import numpy as np
import pyarrow as pa
import pyarrow.parquet as pq

STRATEGY = "fixed"  # "fixed" = R1, "source" = R2
LIMIT = 0  # 0 = all 511,962 docs; a small number = smoke run
KAGGLE_USER = ""  # owner of the output dataset; "" = don't upload

MODEL = "BAAI/bge-small-en-v1.5"
DIM = 384
DOC_BATCH = 1_000  # docs per chunking task
SHARD_ROWS = 250_000  # chunks per output file
FAKE = os.environ.get("GW_FAKE_EMBED") == "1"
ON_KAGGLE = Path("/kaggle/working").exists()
OUT = Path("/kaggle/working") if ON_KAGGLE else Path("data/kaggle_out") / STRATEGY

# chunk.py: from the attached dataset on Kaggle, from the repo locally
found = glob.glob("/kaggle/input/**/chunk.py", recursive=True)
sys.path.insert(0, str(Path(found[0]).parent) if found else "backend/groundwork/ingest")
import chunk as C  # noqa: E402

_counter = None


def _init_worker() -> None:
    global _counter
    _counter = C.Counter(C.TOKENIZER)


def _chunk_batch(task: tuple[int, list]) -> dict:
    """Chunk one batch of docs. Returns column lists in chunk.SCHEMA order."""
    start, docs = task
    recs = {k: [] for k in C.SCHEMA.names}
    for off, (doc_id, src, title, content) in enumerate(docs):
        row = start + off
        pieces = C.chunk_fixed(content, _counter) if STRATEGY == "fixed" else C.chunk_source(content, src, _counter)
        texts = [t for _, t in pieces]
        for idx, ((head, text), n) in enumerate(zip(pieces, _counter.counts(texts) if texts else [])):
            for k, v in (("chunk_id", f"{row}-{idx}"), ("doc_row", row), ("doc_id", doc_id),
                         ("source_type", src), ("title", title or ""), ("section", head),
                         ("chunk_index", idx), ("text", text), ("n_tokens", n)):
                recs[k].append(v)
    return recs


def embed_input(title: str, section: str, text: str) -> str:
    """What the model sees: title, then (source-aware only) the section heading if the text doesn't start
    with it, then the chunk text. Passages get no instruction prefix (bge uses one for queries only)."""
    parts = [title] if title else []
    if STRATEGY == "source" and section and not text.startswith(section):
        parts.append(section)
    parts.append(text)
    return "\n\n".join(parts)


def publish(out: Path) -> None:
    """Save the output folder as a private Kaggle dataset (new dataset, or a new version if it exists)."""
    if not ON_KAGGLE or FAKE or not KAGGLE_USER:
        print("publish: skipped (not on Kaggle, fake run, or no KAGGLE_USER)", flush=True)
        return
    from kaggle_secrets import UserSecretsClient
    token = UserSecretsClient().get_secret("KAGGLE_API_TOKEN")
    cfg = Path.home() / ".kaggle"
    cfg.mkdir(exist_ok=True)
    (cfg / "access_token").write_text(token.strip())
    (cfg / "access_token").chmod(0o600)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "-U", "kaggle"], check=True)
    slug = f"groundwork-chunks-{STRATEGY}"
    (out / "dataset-metadata.json").write_text(json.dumps(
        {"title": slug, "id": f"{KAGGLE_USER}/{slug}", "licenses": [{"name": "CC0-1.0"}]}))
    cli = shutil.which("kaggle") or "kaggle"
    r = subprocess.run([cli, "datasets", "create", "-p", str(out)])
    if r.returncode != 0:  # dataset already exists: add a new version instead
        subprocess.run([cli, "datasets", "version", "-p", str(out), "-m", f"{STRATEGY} limit={LIMIT}"], check=True)
    print(f"publish: saved to https://www.kaggle.com/datasets/{KAGGLE_USER}/{slug}", flush=True)


def doc_tasks(path: str, total: int):
    pf = pq.ParquetFile(path)
    row = 0
    for batch in pf.iter_batches(batch_size=DOC_BATCH, columns=["doc_id", "source_type", "title", "content"]):
        docs = list(zip(*(batch.column(i).to_pylist() for i in range(4))))[: total - row]
        if not docs:
            return
        yield row, docs
        row += len(docs)


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    local = Path(C.DOCS)
    if local.exists():
        docs_path = str(local)
    else:
        from huggingface_hub import hf_hub_download
        docs_path = hf_hub_download("onyx-dot-app/EnterpriseRAG-Bench", "data/documents/test.parquet",
                                    repo_type="dataset")
    total = LIMIT or pq.ParquetFile(docs_path).metadata.num_rows

    info = {"strategy": STRATEGY, "model": MODEL, "max_tokens": C.MAX_TOKENS, "overlap": C.OVERLAP,
            "limit": LIMIT, "python": platform.python_version(), "fake_embed": FAKE}
    if FAKE:
        model = None
    else:
        import torch
        from sentence_transformers import SentenceTransformer
        model = SentenceTransformer(MODEL, device="cuda")
        model.half()
        model.max_seq_length = 512
        info |= {"gpu": torch.cuda.get_device_name(0), "torch": torch.__version__,
                 "sentence_transformers": __import__("sentence_transformers").__version__}
    print(json.dumps(info), flush=True)

    schema = C.SCHEMA.append(pa.field("embedding", pa.list_(pa.float32(), DIM)))
    shard, writer, rows_in_shard = 0, None, 0
    n_docs = n_chunks = 0
    t_embed = 0.0
    t0 = time.perf_counter()
    workers = max(1, (os.cpu_count() or 2) - 1)  # leave one core for the main process, which feeds the GPU
    with Pool(workers, initializer=_init_worker) as pool:
        for recs in pool.imap(_chunk_batch, doc_tasks(docs_path, total)):
            n = len(recs["chunk_id"])
            inputs = [embed_input(t, s, x) for t, s, x in zip(recs["title"], recs["section"], recs["text"])]
            te = time.perf_counter()
            if FAKE:
                vecs = np.zeros((n, DIM), dtype=np.float32)
            else:
                vecs = model.encode(inputs, batch_size=256, normalize_embeddings=True,
                                    convert_to_numpy=True, show_progress_bar=False).astype(np.float32)
            t_embed += time.perf_counter() - te

            table = pa.table(recs, schema=C.SCHEMA).append_column(
                "embedding", pa.FixedSizeListArray.from_arrays(pa.array(vecs.reshape(-1)), DIM))
            if writer is None:
                writer = pq.ParquetWriter(OUT / f"part-{shard:05d}.parquet", schema, compression="zstd")
            writer.write_table(table)
            rows_in_shard += n
            if rows_in_shard >= SHARD_ROWS:
                writer.close()
                writer, shard, rows_in_shard = None, shard + 1, 0

            n_docs += len(set(recs["doc_row"])) if n else 0
            n_chunks += n
            el = time.perf_counter() - t0
            print(f"{n_chunks:,} chunks | {el:.0f}s total | embed {t_embed:.0f}s | "
                  f"{n_chunks / max(t_embed, 1e-9):.0f} chunks/s on GPU", flush=True)
    if writer is not None:
        writer.close()

    wall = time.perf_counter() - t0
    info |= {"docs_with_chunks": n_docs, "docs_total": total, "chunks": n_chunks, "cpu_workers": workers,
             "wall_seconds": round(wall, 1), "embed_seconds": round(t_embed, 1),
             "embed_chunks_per_second": round(n_chunks / max(t_embed, 1e-9), 1),
             "shards": shard + (1 if rows_in_shard else 0)}
    (OUT / "stats.json").write_text(json.dumps(info, indent=2))
    print("done", json.dumps(info), flush=True)
    publish(OUT)


if __name__ == "__main__":
    main()
