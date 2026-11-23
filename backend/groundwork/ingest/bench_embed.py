"""Measure local CPU embedding speed on a random sample of real documents.

Usage: python ingest/bench_embed.py [n_docs] [model]
Prints docs/sec and an extrapolated time for the full corpus (first 512 tokens per doc).
"""
import random
import sys
import time

import pyarrow.parquet as pq
from fastembed import TextEmbedding

DOCS = "data/EnterpriseRAG-Bench/data/documents/test.parquet"
N = int(sys.argv[1]) if len(sys.argv) > 1 else 300
MODEL = sys.argv[2] if len(sys.argv) > 2 else "BAAI/bge-small-en-v1.5"
TOTAL_DOCS = 511_962


def main() -> None:
    pf = pq.ParquetFile(DOCS)
    batch = next(pf.iter_batches(batch_size=50_000, columns=["content"]))
    texts = [t or "" for t in batch.column("content").to_pylist()]
    sample = random.Random(0).sample(texts, N)
    avg_chars = sum(len(t) for t in sample) / N

    model = TextEmbedding(MODEL)
    list(model.embed(sample[:8]))  # warm-up
    t = time.perf_counter()
    vecs = list(model.embed(sample, batch_size=32))
    secs = time.perf_counter() - t

    rate = N / secs
    print(f"model={MODEL} dim={len(vecs[0])} docs={N} avg_chars={avg_chars:.0f}")
    print(f"{secs:.1f}s -> {rate:.1f} docs/s")
    print(f"full corpus, 1 vector per doc (truncated at 512 tokens): ~{TOTAL_DOCS / rate / 3600:.1f} h")


if __name__ == "__main__":
    main()
