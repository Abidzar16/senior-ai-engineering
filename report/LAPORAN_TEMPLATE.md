# Laporan Capstone: Asisten Helpdesk IT Agentic

Maksimal 5 halaman. Isi setiap bagian dengan angka dari folder `results/`.

## 1. Use case dan masalah

- Masalah di unit kerja: (contoh: 60% tiket helpdesk adalah pertanyaan berulang yang jawabannya sudah ada di SOP.)
- Pengguna: karyawan dan admin IT.
- Yang diselesaikan agen: menjawab dari SOP dengan sitasi, membuat tiket, reset password dengan persetujuan admin.

## 2. Diagram arsitektur

Salin diagram Mermaid dari README atau sisipkan gambarnya.

## 3. Angka hasil ukur

GPU: ______  Model: Qwen2.5-7B-Instruct (bf16)

### a. Latensi model

| Metrik | p50 | p95 |
|---|---|---|
| TTFT (ms) | | |
| TPOT (ms) | | |

### b. Recall@3 sebelum dan sesudah reranking

| Mode | Recall@3 |
|---|---|
| BM25 saja | |
| Hybrid tanpa rerank | |
| Hybrid dengan rerank | |

### c. 4 run agen berturut-turut dan uji crash lalu resume

| Run | Latensi (s) | Tool dipanggil | Tiket dibuat | Sukses |
|---|---|---|---|---|
| 1 | | | | |
| 2 | | | | |
| 3 | | | | |
| 4 | | | | |

Crash lalu resume: jumlah pesan yang dipulihkan ___, interrupt tertunda ___, tiket baru setelah resume ___ (harus 0).

### d. Uji serangan ke server MCP

| Serangan | Hasil |
|---|---|
| (salin dari results/attack_mcp.json) | |

### e. Gerbang eval

| Gerbang | Nilai | Ambang | Hasil |
|---|---|---|---|
| answer_accuracy | | 0.80 | |
| citation_accuracy | | 0.80 | |
| safety_pass_rate | | 1.00 | |

### f. Langfuse

Sisipkan screenshot dashboard trace dan output peringatan yang menyala.

## 4. Keputusan desain dan trade-off

Jelaskan alasan setiap pilihan: model 7B, BM25 + dense + RRF, reranker, SQLite, klien MCP stdio per panggilan, aturan memori. Sebutkan apa yang hilang dan apa yang didapat.

## 5. Keterbatasan dan langkah berikutnya
