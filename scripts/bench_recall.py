"""Mengukur recall@k retrieval sebelum dan sesudah reranking.

Recall@k: persentase pertanyaan yang dokumen sumber benarnya muncul di k hasil teratas.
Memakai kasus rag di evals/dataset.jsonl yang punya expected_sources.

Jalankan dari root repo: python -m scripts.bench_recall --k 3
"""
import argparse
import json

import config
from rag.retriever import HybridRetriever


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--k", type=int, default=3)
    args = ap.parse_args()
    cases = [json.loads(l) for l in (config.ROOT / "evals" / "dataset.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    cases = [c for c in cases if c["type"] == "rag" and c["expected_sources"]]
    r = HybridRetriever()
    modes = {
        "bm25_saja": lambda q: [r.chunks[i] for i in r._bm25_rank(q, args.k)],
        "hybrid_tanpa_rerank": lambda q: r.search(q, k=args.k, rerank=False),
        "hybrid_dengan_rerank": lambda q: r.search(q, k=args.k, rerank=True),
    }
    result, misses = {}, {}
    for name, fn in modes.items():
        hits = []
        for c in cases:
            sources = {ch.source for ch in fn(c["question"])}
            hits.append(bool(sources & set(c["expected_sources"])))
        result[name] = round(sum(hits) / len(hits), 3)
        misses[name] = [c["id"] for c, h in zip(cases, hits) if not h]
    out = {"k": args.k, "n_questions": len(cases), "recall": result, "misses": misses}
    config.ROOT.joinpath("results").mkdir(exist_ok=True)
    (config.ROOT / "results" / "recall.json").write_text(json.dumps(out, indent=2), encoding="utf-8")
    print(json.dumps(out, indent=2))


if __name__ == "__main__":
    main()
