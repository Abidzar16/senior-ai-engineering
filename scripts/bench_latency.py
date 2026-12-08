"""Mengukur latensi model di vLLM: TTFT dan TPOT.

TTFT (time to first token): waktu dari permintaan dikirim sampai token pertama diterima.
TPOT (time per output token): (waktu total - TTFT) / (jumlah token output - 1).

Jalankan dari root repo saat vLLM aktif: python -m scripts.bench_latency --runs 20
"""
import argparse
import json
import statistics
import time

from openai import OpenAI

import config

PROMPTS = [
    "Jelaskan langkah mengatasi VPN yang macet di 98%.",
    "Apa yang harus dilakukan jika laptop kantor hilang?",
    "Bagaimana cara memulihkan file yang terhapus di OneDrive?",
    "Tuliskan ringkasan aturan reset password dalam 5 poin.",
]


def one(client: OpenAI, prompt: str, max_tokens: int) -> dict:
    t0 = time.perf_counter()
    ttft, n_tokens = None, 0
    stream = client.chat.completions.create(
        model=config.MODEL_NAME, messages=[{"role": "user", "content": prompt}], max_tokens=max_tokens,
        temperature=0, stream=True, stream_options={"include_usage": True},
        extra_body=config.LLM_EXTRA_BODY,
    )
    for chunk in stream:
        if chunk.choices and chunk.choices[0].delta.content and ttft is None:
            ttft = time.perf_counter() - t0
        if chunk.usage:
            n_tokens = chunk.usage.completion_tokens
    total = time.perf_counter() - t0
    return {"ttft_ms": ttft * 1000, "tpot_ms": (total - ttft) / max(n_tokens - 1, 1) * 1000,
            "output_tokens": n_tokens, "total_s": total}


def pct(values, p):
    values = sorted(values)
    return values[min(len(values) - 1, int(round(p / 100 * (len(values) - 1))))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=20)
    ap.add_argument("--max-tokens", type=int, default=256)
    args = ap.parse_args()
    client = OpenAI(base_url=config.VLLM_BASE_URL, api_key=config.VLLM_API_KEY)
    one(client, "halo", 8)  # pemanasan, tidak dihitung
    rows = [one(client, PROMPTS[i % len(PROMPTS)], args.max_tokens) for i in range(args.runs)]
    summary = {k: {"p50": round(statistics.median(r[k] for r in rows), 1), "p95": round(pct([r[k] for r in rows], 95), 1)}
               for k in ("ttft_ms", "tpot_ms")}
    summary["model"] = config.MODEL_NAME
    summary["runs"] = args.runs
    config.RESULTS_DIR.mkdir(parents=True, exist_ok=True)
    (config.RESULTS_DIR / "latency.json").write_text(json.dumps({"summary": summary, "runs": rows}, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
