"""Inspect EnterpriseRAG-Bench without loading the whole corpus into memory.

Usage: python ingest/inspect_dataset.py [data_dir]
"""
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

DATA = Path(sys.argv[1] if len(sys.argv) > 1 else "data/EnterpriseRAG-Bench/data")


def describe(path: Path) -> pq.ParquetFile:
    pf = pq.ParquetFile(path)
    md = pf.metadata
    print(f"\n== {path.name}: {md.num_rows:,} rows, {md.num_row_groups} row groups")
    print(pf.schema_arrow)
    return pf


def main() -> None:
    q = describe(DATA / "questions" / "test.parquet")
    qt = q.read()
    cols = qt.column_names
    for col in ("question_type", "source_types"):
        if col in cols:
            print(f"\n{col} counts:")
            vals = qt.column(col).to_pylist()
            flat = [v for x in vals for v in (x if isinstance(x, list) else [x])]
            for k, n in Counter(flat).most_common():
                print(f"  {n:5d}  {k}")
    print("\nfirst question row:")
    for k, v in qt.slice(0, 1).to_pylist()[0].items():
        print(f"  {k}: {str(v)[:300]}")

    d = describe(DATA / "documents" / "test.parquet")
    small = [f.name for f in d.schema_arrow if f.name not in ("content", "text", "body")]
    source_col = next((c for c in ("source", "source_type", "connector") if c in d.schema_arrow.names), None)
    text_col = next((c for c in ("content", "text", "body") if c in d.schema_arrow.names), None)
    counts, chars, n = Counter(), 0, 0
    for batch in d.iter_batches(batch_size=20_000, columns=[c for c in (source_col, text_col) if c]):
        if source_col:
            counts.update(batch.column(source_col).to_pylist())
        if text_col:
            chars += sum(len(t or "") for t in batch.column(text_col).to_pylist())
        n += batch.num_rows
    print(f"\ndocuments scanned: {n:,}")
    if source_col:
        print(f"by {source_col}:")
        for k, c in counts.most_common():
            print(f"  {c:8,d}  {k}")
    if text_col:
        print(f"total chars in {text_col}: {chars:,} (avg {chars // max(n, 1):,}/doc, ~{chars // 4:,} tokens)")
    print("\nfirst document (non-text fields):")
    first = next(d.iter_batches(batch_size=1)).to_pylist()[0]
    for k, v in first.items():
        print(f"  {k}: {str(v)[:200]}")


if __name__ == "__main__":
    main()
