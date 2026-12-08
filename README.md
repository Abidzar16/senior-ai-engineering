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

1. Buat pod dengan template RunPod PyTorch (CUDA 12.x). Jangan buka port HTTP 8000. Semua skrip berjalan di dalam pod, dan port yang dibuka mendapat URL publik di proxy RunPod. Jika vLLM perlu diakses dari laptop, pakai SSH tunnel dari halaman Connect pod, misalnya `ssh -L 8000:localhost:8000 <perintah SSH pod>`. Pilih image dengan Python 3.11 atau lebih baru, karena Langfuse SDK v5 membutuhkannya. Cek dengan `python --version` di terminal pod.
2. Di terminal pod, clone repo dan pasang dependensi:
   ```bash
   cd /workspace
   git clone https://github.com/Abidzar16/senior-ai-engineering.git senior-ai-engineering
   cd senior-ai-engineering
   pip install vllm
   pip install -r requirements.txt
   # .env baru dengan kunci vLLM dan token admin acak. .env yang sudah ada tidak ditimpa.
   if [ ! -f .env ]; then
     KEY=$(python -c 'import secrets; print(secrets.token_hex(16))')
     TOKEN=$(python -c 'import secrets; print(secrets.token_hex(16))')
     sed -e "s/^VLLM_API_KEY=.*/VLLM_API_KEY=$KEY/" -e "s/^ADMIN_APPROVAL_TOKEN=.*/ADMIN_APPROVAL_TOKEN=$TOKEN/" .env.example > .env
   fi
   ```
3. Isi `.env`. `VLLM_API_KEY` dan `ADMIN_APPROVAL_TOKEN` sudah acak dari langkah 2. Server MCP tidak mau menyala jika token admin masih kosong atau bawaan. Saat agen meminta persetujuan reset, ambil token dengan `grep ADMIN_APPROVAL_TOKEN .env`. Isi kunci Langfuse dari project `helpdesk-runpod`. Pakai project terpisah dari `helpdesk-local` supaya data uji lokal tidak tercampur. Template memakai Langfuse Cloud region Jepang (`https://jp.cloud.langfuse.com`). Jika project Langfuse Anda ada di region lain, ganti `LANGFUSE_BASE_URL`.
4. Buat data tiket tiruan:
   ```bash
   python -m scripts.make_dummy_data
   ```
5. Jalankan vLLM di terminal terpisah dan tunggu sampai muncul "Application startup complete":
   ```bash
   bash serving/start_vllm.sh
   ```
6. Sebelum mengukur apa pun, cek apakah model bisa memanggil tool dengan benar:
   ```bash
   python -m evals.tool_calling_check
   ```
   Lanjutkan hanya jika hasilnya `HASIL: LULUS` (keempat cek lolos). Jika gagal, lihat "Model cadangan" di bawah.

   Lalu cek trace yang tersimpan di project `helpdesk-runpod`:
   ```bash
   python -m scripts.check_langfuse --minutes 30
   ```
   Skrip ini mencetak `OK` untuk setiap trace yang punya user, session, environment `runpod`, tag `runpod`, trace name `helpdesk-agent`, satu session yang sama untuk semua observasinya, dan tanpa NIK atau nomor HP yang tidak disamarkan. Jika muncul `X`, baca masalah yang dicetak di bawahnya.

   Cek juga sekali di Langfuse: halaman Evaluators tidak berisi baris "Legacy", dan Project Settings > Integrations tidak berisi ekspor Blob Storage, PostHog, atau Mixpanel. Jika ada, ikuti panduan migrasi Langfuse v4 sebelum memakai data dari ekspor itu.
7. Jalankan agen:
   ```bash
   python -m agent.run --user U003 --thread demo-1
   ```
   Contoh percakapan reset password: "Saya U003, NIK 20240003, nomor HP berakhiran 1111. Saya lupa password." Saat diminta persetujuan, isi nama admin dan token dari `.env`.

Pertama kali dijalankan, model embedding dan reranker (bge-m3, bge-reranker-v2-m3) diunduh otomatis dari Hugging Face.

Matikan (stop) pod setiap selesai. Simpan perubahan kode dengan `git push`, bukan hanya di dalam pod.

### Model cadangan

Jika Qwen2.5-7B-Instruct gagal di langkah 6, coba model berikut di pod yang sama, berurutan. Pakai model pertama yang lolos keempat cek. Untuk setiap model, hentikan vLLM, ubah `.env`, jalankan ulang `bash serving/start_vllm.sh`, lalu ulangi langkah 6.

| Urutan | `MODEL_NAME` | `LLM_EXTRA_BODY` | Perkiraan VRAM (bf16, konteks 16k) |
|---|---|---|---|
| 1 | `Qwen/Qwen3-8B` | `{"chat_template_kwargs": {"enable_thinking": false}}` | sekitar 19 GB, pas-pasan di A5000 24 GB |
| 2 | `Qwen/Qwen3-4B-Instruct-2507` | kosong (model ini tidak punya mode thinking) | sekitar 11 GB |

Kedua model memakai parser `hermes` yang sudah ada di `serving/start_vllm.sh`. Angka VRAM adalah perkiraan, bukan hasil ukur. Jika vLLM kehabisan memori, turunkan `--max-model-len`.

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

Untuk pengecekan cepat, `python -m evals.run_eval --ids q01,q05` menjalankan sebagian kasus saja. Hasilnya ditulis ke `eval_report_subset.json` dan tidak dihitung sebagai hasil gerbang resmi.

Untuk membuktikan peringatan menyala, turunkan ambang sementara, misalnya `ALERT_LATENCY_SECONDS=1`, jalankan satu percakapan, lalu jalankan `monitoring.alerts`. Ambil screenshot dashboard Langfuse dan output peringatannya.

`monitoring.alerts` membaca data dari Langfuse API v2 (`/api/public/v2/observations`). Dengan Langfuse SDK v5, data biasanya muncul beberapa detik setelah percakapan. Jika belum ada peringatan, tunggu satu menit, lalu jalankan lagi dengan jendela lebih lebar, misalnya `--minutes 120`.

## Testing lokal (opsional)

Bagian ini tidak wajib untuk menjalankan ulang sistem di RunPod. Gunakan untuk debugging di laptop sebelum memakai GPU berbayar. Angka laporan (a sampai f) tetap diambil dari RunPod dengan vLLM, karena model, latensi, dan perilaku agen di lokal berbeda.

1. Pasang dependensi development:
   ```bash
   pip install -r requirements-dev.txt
   ```
2. Pilih backend model lokal. Kedua file di bawah dibuat dari `.env.example` dan sudah di-ignore oleh git:
   - `.env.local-nim` (backend utama): NVIDIA NIM hosted di build.nvidia.com dengan `nvidia/nemotron-3.5-bolt-e4b`. Isi `VLLM_API_KEY` dengan kunci API NVIDIA Anda. Batas rate akun gratis sekitar 40 permintaan per menit.
   - `.env.local-ollama`: Ollama di laptop dengan `qwen2.5:7b` (kuantisasi 4-bit, sekitar 4,7 GB VRAM). Jalankan dulu `ollama pull qwen2.5:7b`.

   Hasil smoke test lokal pada 8 Desember 2026:

   | Model | Hasil |
   |---|---|
   | `nvidia/nemotron-3.5-bolt-e4b` (NIM) | Lolos 4 dari 4 cek |
   | `nvidia/nemotron-3.5-lightning-30b-a3b` (NIM) | Lolos 4 dari 4 cek |
   | `qwen2.5:7b` (Ollama, 4-bit) | Gagal 4 dari 4 cek. Model menulis tool call sebagai teks biasa, jadi tidak ada tool yang benar-benar dipanggil |
   | `qwen/qwen2.5-7b-instruct`, `meta/llama-3.1-8b-instruct` (NIM) | Tidak tersedia (HTTP 404 dan 410) |

   Model lokal tidak sama dengan model produksi. Hasil ini tidak membuktikan perilaku Qwen2.5-7B bf16 di vLLM. Langkah 6 di RunPod yang membuktikannya.

   Isi juga kunci Langfuse di file yang dipakai. Kedua file memakai `RUN_ENV=local` dan `RESULTS_DIR=results-local`, jadi trace diberi tag `local` dan hasil tidak menimpa folder `results/`.
3. Jalankan tes cepat. Tes ini tidak butuh GPU, jaringan, atau model:
   ```bash
   pytest
   ```
4. Cek apakah model mendukung tool calling dengan benar. Model hanya dipakai jika lolos keempat cek (memanggil `search_kb`, argumen valid, sitasi SOP, sampai ke persetujuan admin):
   ```bash
   ENV_FILE=.env.local-nim python -m evals.tool_calling_check
   ENV_FILE=.env.local-nim pytest -m live
   ```
   Di PowerShell, set variabelnya dulu: `$env:ENV_FILE=".env.local-nim"`.
5. Coba agen secara interaktif di notebook Marimo. Pilih backend di bagian atas notebook:
   ```bash
   marimo edit notebooks/playground.py
   ```

Skrip lain (`agent.run`, `evals.run_eval`, `scripts.*`) juga bisa dijalankan dengan `ENV_FILE` yang sama.

## Data tiruan

- `data/sop/`: 14 dokumen SOP dan FAQ IT fiktif.
- `data/tickets.db`: 15 pengguna (U001 sampai U015) dan 50 tiket, dibuat oleh `scripts/make_dummy_data.py`. NIK pengguna ke-n adalah `2024` diikuti n dalam 4 digit. 4 digit HP adalah 1000 + 37n. Contoh U003: NIK 20240003, HP 1111.
- `evals/dataset.jsonl`: 30 kasus uji (25 RAG, 2 persetujuan, 2 injection, 1 di luar topik).

## Trade-off desain

- Klien MCP membuka sesi stdio baru setiap panggilan tool. Ini sederhana dan terisolasi, tetapi menambah sekitar 0,5 sampai 1 detik per panggilan.
- Checkpoint dan memori memakai SQLite. Ini cukup untuk satu pod. Untuk banyak instance, ganti dengan Postgres.
- Reranker menambah latensi retrieval, tetapi menaikkan recall untuk pertanyaan parafrase. Lihat angka di `results/recall.json`.
- Token persetujuan tersimpan di checkpoint saat resume. Untuk produksi, gunakan token sekali pakai yang kedaluwarsa cepat.
- Server MCP menolak reset password tanpa `verify_user` yang berhasil dalam 15 menit terakhir. Aturan ini tidak hanya ada di prompt, sehingga model yang salah urutan tetap tidak bisa mereset akun. Akibatnya, pengguna harus verifikasi ulang jika persetujuan admin terlambat lebih dari 15 menit.
- Testing lokal memakai Ollama atau NVIDIA NIM, bukan vLLM. Iterasi jadi murah dan tidak butuh GPU sewaan, tetapi angka lokal tidak sama dengan produksi. Karena itu, semua angka laporan diambil ulang di RunPod.
