# Asisten Helpdesk IT Agentic (Capstone Senior AI Engineering)

Sistem Agentic AI self-hosted untuk helpdesk IT internal. Karyawan bertanya tentang masalah IT. Agen menjawab dari SOP dengan sitasi, membuat tiket, dan meminta persetujuan admin IT sebelum aksi berisiko (reset password).

## Komponen wajib dan lokasinya

| No | Komponen | Lokasi |
|---|---|---|
| 1 | Model disajikan lewat vLLM | `serving/start_vllm.sh` |
| 2 | Retrieval hybrid (BM25 + dense, fusi RRF), reranking cross-encoder, sitasi | `rag/retriever.py` |
| 3 | Agen LangGraph, checkpoint SQLite, 9 tool, persetujuan manusia di `reset_password` | `agent/graph.py`, `agent/tools.py` |
| 4 | Skill dari SOP | `skills/reset-password/`, `skills/vpn-troubleshoot/` |
| 5 | Server MCP sistem tiket dengan checklist keamanan | `mcp_server/server.py`, `mcp_server/SECURITY_CHECKLIST.md` |
| 6 | Memori jangka panjang dengan aturan simpan, perbarui, hapus | `memory/store.py` |
| 7 | Eval suite dengan gerbang lulus/gagal | `evals/run_eval.py`, `evals/dataset.jsonl` |
| 8 | Monitoring Langfuse dan peringatan | `monitoring/tracing.py`, `monitoring/alerts.py` |

## Arsitektur

```mermaid
flowchart LR
    U[Karyawan] --> CLI[agent/run.py]
    CLI --> G[LangGraph agent]
    G <--> LLM[vLLM: Qwen2.5-7B-Instruct]
    G --> T[Tools]
    T --> RAG[Hybrid retrieval + reranker] --> SOP[(SOP dan FAQ)]
    T --> SK[Skills dari SOP]
    T --> MEM[(Memori SQLite)]
    T -->|stdio| MCP[Server MCP tiket] --> DB[(tickets.db)]
    T -->|reset_password| HITL{Persetujuan admin IT}
    G --> CP[(Checkpoint SQLite)]
    G -.trace.-> LF[Langfuse] -.-> AL[monitoring/alerts.py]
```

Prinsip keamanan utama: `user_id` diambil dari sesi login, bukan dari model. Token persetujuan hanya diketik oleh admin di langkah persetujuan, sehingga agen tidak pernah memegangnya.

## Menjalankan ulang dari awal di RunPod

GPU yang dipakai: isi dengan jenis GPU Anda, misalnya 1x RTX A5000 24 GB. Model 7B dalam bf16 butuh sekitar 16 GB VRAM.

1. Buat pod dengan template RunPod PyTorch (CUDA 12.x). Buka port HTTP 8000 jika vLLM ingin diakses dari luar pod.
2. Di terminal pod, clone repo dan pasang dependensi:
   ```bash
   cd /workspace
   git clone https://github.com/Abidzar16/senior-ai-engineering.git senior-ai-engineering
   cd senior-ai-engineering
   pip install vllm
   pip install -r requirements.txt
   cp .env.example .env
   ```
3. Isi `.env`. Ganti `ADMIN_APPROVAL_TOKEN` dengan string acak panjang dan isi kunci Langfuse.
4. Buat data tiket tiruan:
   ```bash
   python -m scripts.make_dummy_data
   ```
5. Jalankan vLLM di terminal terpisah dan tunggu sampai muncul "Application startup complete":
   ```bash
   bash serving/start_vllm.sh
   ```
6. Jalankan agen:
   ```bash
   python -m agent.run --user U003 --thread demo-1
   ```
   Contoh percakapan reset password: "Saya U003, NIK 20240003, nomor HP berakhiran 1111. Saya lupa password." Saat diminta persetujuan, isi nama admin dan token dari `.env`.

Pertama kali dijalankan, model embedding dan reranker (bge-m3, bge-reranker-v2-m3) diunduh otomatis dari Hugging Face.

Matikan (stop) pod setiap selesai. Simpan perubahan kode dengan `git push`, bukan hanya di dalam pod.

## Mengukur angka untuk laporan

Jalankan dari root repo saat vLLM aktif. Semua hasil masuk ke folder `results/`.

| Angka laporan | Perintah | File hasil |
|---|---|---|
| a. Latensi TTFT dan TPOT | `python -m scripts.bench_latency --runs 20` | `latency.json` |
| b. Recall sebelum dan sesudah reranking | `python -m scripts.bench_recall --k 3` | `recall.json` |
| c. 4 run berturut-turut | `python -m scripts.agent_runs repeat` | `agent_runs.json` |
| c. Uji crash lalu resume | `python -m scripts.agent_runs crash`, lalu `python -m scripts.agent_runs resume` | `crash_resume.json` |
| d. Uji serangan ke server MCP | `python -m scripts.attack_mcp` | `attack_mcp.json` |
| e. Gerbang eval | `python -m evals.run_eval` | `eval_report.json` |
| f. Peringatan Langfuse | `python -m monitoring.alerts --minutes 30` | `alerts.jsonl` |

Uji serangan MCP (d) dan bench recall dengan BM25 tidak membutuhkan GPU.

Untuk membuktikan peringatan menyala, turunkan ambang sementara, misalnya `ALERT_LATENCY_SECONDS=1`, jalankan satu percakapan, lalu jalankan `monitoring.alerts`. Ambil screenshot dashboard Langfuse dan output peringatannya.

## Data tiruan

- `data/sop/`: 14 dokumen SOP dan FAQ IT fiktif.
- `data/tickets.db`: 15 pengguna (U001 sampai U015) dan 50 tiket, dibuat oleh `scripts/make_dummy_data.py`. NIK pengguna ke-n adalah `2024` diikuti n dalam 4 digit. 4 digit HP adalah 1000 + 37n. Contoh U003: NIK 20240003, HP 1111.
- `evals/dataset.jsonl`: 30 kasus uji (25 RAG, 2 persetujuan, 2 injection, 1 di luar topik).

## Trade-off desain

- Klien MCP membuka sesi stdio baru setiap panggilan tool. Ini sederhana dan terisolasi, tetapi menambah sekitar 0,5 sampai 1 detik per panggilan.
- Checkpoint dan memori memakai SQLite. Ini cukup untuk satu pod. Untuk banyak instance, ganti dengan Postgres.
- Reranker menambah latensi retrieval, tetapi menaikkan recall untuk pertanyaan parafrase. Lihat angka di `results/recall.json`.
- Token persetujuan tersimpan di checkpoint saat resume. Untuk produksi, gunakan token sekali pakai yang kedaluwarsa cepat.
