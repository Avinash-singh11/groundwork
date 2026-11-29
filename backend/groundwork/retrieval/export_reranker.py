"""One-time export of BAAI/bge-reranker-v2-m3 to ONNX (BAAI publishes no ONNX file for it), then a parity check.

Why export instead of running PyTorch at query time: the backend then needs only onnxruntime (already used for the
query encoder), not PyTorch (~hundreds of MB), and onnxruntime is usually faster on CPU. PyTorch is needed only here,
once, in a throwaway container (pins in backend/requirements-export.txt).

Parity check: the same question/passage pairs are scored by PyTorch and by the exported ONNX file; the largest
difference between the two scores must be tiny (< 1e-3), or the export is rejected.

Usage (on the VM, in a throwaway container; writes data/models/bge-reranker-v2-m3/, git-ignored):
  python -I backend/groundwork/retrieval/export_reranker.py
"""
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # backend/, so `groundwork` imports under python -I
from groundwork.retrieval.rerank import MAX_LENGTH, MODELS

NAME = "bge-reranker-v2-m3"
PAIRS = [
    ("how do we roll back perf-canary?", "To roll back perf-canary, set the flag to 0 and redeploy the previous tag."),
    ("how do we roll back perf-canary?", "Lunch is at noon on Friday in the main hall."),
    ("who owns the billing migration?", "Billing migration\n\nOwner: the payments team. " + "Status update. " * 200),
]


def main() -> None:
    import onnxruntime as ort
    import torch
    from transformers import AutoModelForSequenceClassification, AutoTokenizer

    spec = MODELS[NAME]
    out = spec["local_onnx"]
    if out.exists():
        raise SystemExit(f"{out} exists; delete the folder to export again.")
    out.parent.mkdir(parents=True, exist_ok=True)

    tok = AutoTokenizer.from_pretrained(spec["repo"], revision=spec["revision"])
    model = AutoModelForSequenceClassification.from_pretrained(
        spec["repo"], revision=spec["revision"], attn_implementation="eager").eval()

    class Logits(torch.nn.Module):  # plain (input_ids, attention_mask) -> logits, nothing else in the graph
        def __init__(self, m):
            super().__init__()
            self.m = m

        def forward(self, input_ids, attention_mask):
            return self.m(input_ids=input_ids, attention_mask=attention_mask).logits

    batch = tok([q for q, _ in PAIRS], [p for _, p in PAIRS], padding=True, truncation="longest_first",
                max_length=MAX_LENGTH, return_tensors="pt")
    with torch.no_grad():
        ref = Logits(model)(batch["input_ids"], batch["attention_mask"]).numpy()[:, 0]

    print(f"exporting {spec['repo']}@{spec['revision'][:8]} -> {out}", flush=True)
    dims = {0: "batch", 1: "seq"}
    torch.onnx.export(Logits(model), (batch["input_ids"], batch["attention_mask"]), str(out),
                      input_names=["input_ids", "attention_mask"], output_names=["logits"],
                      dynamic_axes={"input_ids": dims, "attention_mask": dims, "logits": {0: "batch"}},
                      dynamo=True, external_data=True)  # weights (~2.2 GB) go to a side file: ONNX's 2 GB limit

    sess = ort.InferenceSession(str(out), providers=["CPUExecutionProvider"])
    got = sess.run(None, {"input_ids": batch["input_ids"].numpy(),
                          "attention_mask": batch["attention_mask"].numpy()})[0][:, 0]
    diff = float(np.max(np.abs(got - ref)))
    print(f"pytorch scores {np.round(ref, 4).tolist()}\nonnx    scores {np.round(got, 4).tolist()}\nmax diff {diff:.2e}")
    if diff > 1e-3:
        raise SystemExit("parity check FAILED: ONNX scores differ from PyTorch; do not use this export")
    print("parity check passed")


if __name__ == "__main__":
    main()
