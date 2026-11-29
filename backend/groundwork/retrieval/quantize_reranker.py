"""int8 dynamic quantization of the two bge rerankers (R4 speed step), then a score check against fp32.

Dynamic quantization: the weights of every matrix multiply are stored as 8-bit integers (with one scale per output
channel), and each layer's input is converted to 8 bits on the fly at run time. The model gets ~4x smaller and the
matrix multiplies run on the CPU's int8 instructions (ARM SDOT here), which is usually 2-3x faster than fp32.
The cost can be a small loss of accuracy, so the int8 model is only used if the recall eval says it holds up.

Check printed here: fp32 vs int8 scores on a few pairs, and whether they rank the pairs in the same order.
Unlike the export check, the scores are NOT expected to match exactly; the real test is the dev-100 recall run.

Usage (on the VM, needs `onnx`; no PyTorch):
  python -I backend/groundwork/retrieval/quantize_reranker.py [--model bge-reranker-base]
"""
import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))  # backend/, so `groundwork` imports under python -I
from groundwork.retrieval.export_reranker import PAIRS
from groundwork.retrieval.rerank import MODELS, Reranker

EXTRA = [("who owns the billing migration?", "Re: billing migration\n\nPriya is taking over the migration from "
          "next sprint; ping her for access."),
         ("who owns the billing migration?", "Office wifi password changes every Monday.")]


def fp32_path(name: str) -> str:
    spec = MODELS[name]
    if "local_onnx" in spec:
        return str(spec["local_onnx"])
    from huggingface_hub import hf_hub_download
    return hf_hub_download(spec["repo"], spec["repo_onnx"], revision=spec["revision"])


def main() -> None:
    import onnx
    from onnxruntime.quantization import QuantType, quantize_dynamic

    ap = argparse.ArgumentParser()
    ap.add_argument("--model", choices=[m for m in MODELS if not m.endswith("-int8")], action="append")
    names = ap.parse_args().model or ["bge-reranker-base", "bge-reranker-v2-m3", "ms-marco-MiniLM-L6-v2"]
    for name in names:
        src, dst = fp32_path(name), MODELS[f"{name}-int8"]["local_onnx"]
        if dst.exists():
            print(f"{dst} exists; skipping (delete the folder to quantize again)")
            continue
        dst.parent.mkdir(parents=True, exist_ok=True)
        print(f"quantizing {name}: {src} -> {dst}", flush=True)
        quantize_dynamic(src, str(dst), weight_type=QuantType.QInt8, per_channel=True)
        ops = [n.op_type for n in onnx.load(str(dst), load_external_data=False).graph.node]
        size = sum(f.stat().st_size for f in dst.parent.iterdir())
        print(f"  int8 nodes: {ops.count('DynamicQuantizeMatMul') + ops.count('MatMulInteger')}"
              f" quantized matmuls, {ops.count('MatMul')} fp32 matmuls left; size {size / 1e6:.0f} MB")

        pairs = PAIRS + EXTRA
        scores = {}
        for variant in (name, f"{name}-int8"):
            rr = Reranker(variant, batch=1)  # batch 1: no padding, so only precision differs
            scores[variant] = [rr.score(q, [p])[0] for q, p in pairs]
        a, b = scores[name], scores[f"{name}-int8"]
        order = lambda xs: sorted(range(len(xs)), key=lambda i: -xs[i])  # noqa: E731
        print(f"  fp32 {[round(x, 3) for x in a]}\n  int8 {[round(x, 3) for x in b]}\n"
              f"  max diff {max(abs(x - y) for x, y in zip(a, b)):.3f}; same ranking of the {len(pairs)} pairs: "
              f"{order(a) == order(b)}")


if __name__ == "__main__":
    main()
