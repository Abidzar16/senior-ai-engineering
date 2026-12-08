"""Retrieval hybrid (BM25 + dense) dengan fusi RRF, reranking cross-encoder, dan sitasi.

Alur:
1. Dokumen SOP dipotong per bagian "## " supaya setiap chunk punya sitasi yang jelas.
2. BM25 menangkap kata kunci persis (kode error, nama printer, angka).
3. Embedding dense menangkap makna (parafrase, sinonim).
4. Reciprocal Rank Fusion (RRF) menggabungkan dua daftar peringkat tanpa perlu menyamakan skala skor.
5. Cross-encoder menilai ulang kandidat teratas terhadap pertanyaan.
"""
from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass
from functools import lru_cache

import numpy as np
from rank_bm25 import BM25Okapi

import config

RRF_K = 60  # konstanta standar RRF


@dataclass
class Chunk:
    chunk_id: int
    source: str  # nama file
    section: str  # judul bagian
    text: str

    @property
    def citation(self) -> str:
        return f"{self.source}#{self.section}"


def _tokenize(text: str) -> list[str]:
    return re.findall(r"[a-z0-9\-\.]+", text.lower())


def load_chunks() -> list[Chunk]:
    chunks: list[Chunk] = []
    for path in sorted(config.SOP_DIR.glob("*.md")):
        raw = path.read_text(encoding="utf-8")
        title = raw.splitlines()[0].lstrip("# ").strip()
        for part in re.split(r"\n(?=## )", raw):
            lines = part.strip().splitlines()
            if not lines or lines[0].startswith("# "):
                if len(lines) <= 1:
                    continue
                section, body = "Ringkasan", "\n".join(lines[1:])
            else:
                section, body = lines[0].lstrip("# ").strip(), "\n".join(lines[1:])
            # Judul dokumen ikut di teks chunk supaya konteksnya tidak hilang.
            chunks.append(Chunk(len(chunks), path.name, section, f"{title} - {section}\n{body.strip()}"))
    return chunks


class HybridRetriever:
    def __init__(self, use_dense: bool = True, embedder=None, reranker=None):
        """embedder dan reranker bisa diganti objek lain dengan method encode/predict, misalnya untuk tes."""
        self.chunks = load_chunks()
        self.bm25 = BM25Okapi([_tokenize(c.text) for c in self.chunks])
        self.use_dense = use_dense and config.EMBED_MODEL.lower() != "none"
        self._embedder = embedder
        self._doc_emb = None
        self._reranker = reranker

    # ---- dense ----
    def _ensure_dense(self) -> None:
        if self._doc_emb is not None:
            return
        if self._embedder is None:
            from sentence_transformers import SentenceTransformer

            self._embedder = SentenceTransformer(config.EMBED_MODEL)
        # Nama file cache memuat hash isi chunk dan nama model. Mengubah satu kata di SOP
        # atau mengganti model embedding otomatis membuat cache baru.
        digest = hashlib.sha256(config.EMBED_MODEL.encode())
        for c in self.chunks:
            digest.update(b"\0" + c.citation.encode() + b"\0" + c.text.encode())
        cache = config.INDEX_DIR / f"embeddings-{digest.hexdigest()[:16]}.npy"
        if cache.exists():
            self._doc_emb = np.load(cache)
        else:
            self._doc_emb = self._embedder.encode(
                [c.text for c in self.chunks], normalize_embeddings=True, show_progress_bar=False
            )
            config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
            np.save(cache, self._doc_emb)

    def _dense_rank(self, query: str, n: int) -> list[int]:
        self._ensure_dense()
        q = self._embedder.encode([query], normalize_embeddings=True)[0]
        return list(np.argsort(-(self._doc_emb @ q))[:n])

    def _bm25_rank(self, query: str, n: int) -> list[int]:
        return list(np.argsort(-self.bm25.get_scores(_tokenize(query)))[:n])

    # ---- fusi dan rerank ----
    def hybrid(self, query: str, n: int = 20) -> list[Chunk]:
        ranks = [self._bm25_rank(query, n)]
        if self.use_dense:
            ranks.append(self._dense_rank(query, n))
        scores: dict[int, float] = {}
        for ranking in ranks:
            for pos, idx in enumerate(ranking):
                scores[int(idx)] = scores.get(int(idx), 0.0) + 1.0 / (RRF_K + pos + 1)
        ordered = sorted(scores, key=scores.get, reverse=True)[:n]
        return [self.chunks[i] for i in ordered]

    def rerank(self, query: str, candidates: list[Chunk], k: int) -> list[Chunk]:
        if self._reranker is None:
            from sentence_transformers import CrossEncoder

            self._reranker = CrossEncoder(config.RERANK_MODEL)
        scores = self._reranker.predict([(query, c.text) for c in candidates])
        return [c for _, c in sorted(zip(scores, candidates), key=lambda x: -x[0])][:k]

    def search(self, query: str, k: int = 5, rerank: bool = True) -> list[Chunk]:
        candidates = self.hybrid(query, n=20)
        return self.rerank(query, candidates, k) if rerank else candidates[:k]


@lru_cache(maxsize=1)
def get_retriever() -> HybridRetriever:
    return HybridRetriever()


def format_context(chunks: list[Chunk]) -> str:
    """Teks konteks untuk LLM. Setiap potongan diberi label sitasi [n]."""
    return "\n\n".join(f"[{i}] ({c.citation})\n{c.text}" for i, c in enumerate(chunks, start=1))
