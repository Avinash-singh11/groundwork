"""Build the two folders the Kaggle CLI uploads, under data/kaggle_build/ (git-ignored).

  data/kaggle_build/code/    chunk.py + dataset-metadata.json  -> private dataset <user>/groundwork-code
  data/kaggle_build/kernel/  embed.py + kernel-metadata.json   -> GPU script kernel <user>/groundwork-embed-<strategy>

Your Kaggle username goes only into these generated files, never into the repo.

Usage: python notebooks/kaggle_embed/prepare.py --user KAGGLE_USERNAME --strategy fixed [--limit 20000]
"""
import argparse
import json
import re
import shutil
from pathlib import Path

HERE = Path(__file__).parent
BUILD = Path("data/kaggle_build")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--user", required=True, help="your Kaggle username")
    ap.add_argument("--strategy", choices=["fixed", "source"], required=True)
    ap.add_argument("--limit", type=int, default=0, help="docs to process; 0 = all (use e.g. 20000 for a smoke run)")
    args = ap.parse_args()

    code, kernel = BUILD / "code", BUILD / "kernel"
    for d in (code, kernel):
        d.mkdir(parents=True, exist_ok=True)

    shutil.copy("backend/groundwork/ingest/chunk.py", code / "chunk.py")
    (code / "dataset-metadata.json").write_text(json.dumps({
        "title": "groundwork-code",
        "id": f"{args.user}/groundwork-code",
        "licenses": [{"name": "CC0-1.0"}],
    }, indent=2))

    src = (HERE / "embed.py").read_text()
    src = re.sub(r'^STRATEGY = "\w+"', f'STRATEGY = "{args.strategy}"', src, count=1, flags=re.M)
    src = re.sub(r"^LIMIT = \d+", f"LIMIT = {args.limit}", src, count=1, flags=re.M)
    src = re.sub(r'^KAGGLE_USER = ""', f'KAGGLE_USER = "{args.user}"', src, count=1, flags=re.M)
    (kernel / "embed.py").write_text(src)
    slug = f"groundwork-embed-{args.strategy}"
    (kernel / "kernel-metadata.json").write_text(json.dumps({
        "id": f"{args.user}/{slug}",
        "title": slug,
        "code_file": "embed.py",
        "language": "python",
        "kernel_type": "script",
        "is_private": "true",
        "enable_gpu": "true",
        "enable_internet": "true",
        "machine_shape": "NvidiaTeslaT4",
        "dataset_sources": [f"{args.user}/groundwork-code"],
        "competition_sources": [],
        "kernel_sources": [],
        "model_sources": [],
    }, indent=2))
    print(f"built {code} and {kernel} (strategy={args.strategy}, limit={args.limit or 'all'})")


if __name__ == "__main__":
    main()
