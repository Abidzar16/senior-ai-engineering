"""Cache embedding SOP tidak boleh basi setelah isi SOP atau model embedding berubah."""
import hashlib

import numpy as np
import pytest

import config
from rag.retriever import HybridRetriever


class CountingEmbedder:
    """Embedder palsu yang deterministik. Mencatat berapa teks dokumen yang di-encode."""

    def __init__(self):
        self.encoded_texts = 0

    def encode(self, texts, normalize_embeddings=True, show_progress_bar=False):
        if len(texts) > 1:
            self.encoded_texts += len(texts)
        rows = [np.frombuffer(hashlib.sha256(t.encode()).digest(), dtype=np.uint8).astype(float) for t in texts]
        return np.array([r / np.linalg.norm(r) for r in rows])


@pytest.fixture
def sop_dir(tmp_path, monkeypatch):
    sop = tmp_path / "sop"
    sop.mkdir()
    (sop / "it-003-vpn.md").write_text(
        "# VPN\n\n## Gejala dan solusi\nJalankan ipconfig /flushdns.\n\n## Eskalasi\nHubungi IT.\n", encoding="utf-8"
    )
    (sop / "it-009-wifi.md").write_text("# WiFi\n\n## Koneksi\nPilih jaringan KANTOR.\n", encoding="utf-8")
    monkeypatch.setattr(config, "SOP_DIR", sop)
    monkeypatch.setattr(config, "INDEX_DIR", tmp_path / "index")
    monkeypatch.setattr(config, "EMBED_MODEL", "fake-embed-a")
    return sop


def _search(embedder):
    return HybridRetriever(embedder=embedder).search("vpn flushdns", k=2, rerank=False)


def test_second_retriever_reuses_cached_embeddings(sop_dir):
    first, second = CountingEmbedder(), CountingEmbedder()
    _search(first)
    _search(second)

    assert first.encoded_texts == 3
    assert second.encoded_texts == 0


def test_editing_an_sop_without_changing_section_count_rebuilds_the_cache(sop_dir):
    _search(CountingEmbedder())
    vpn = sop_dir / "it-003-vpn.md"
    vpn.write_text(vpn.read_text(encoding="utf-8").replace("flushdns", "flushdns lalu restart"), encoding="utf-8")

    after_edit = CountingEmbedder()
    _search(after_edit)

    assert after_edit.encoded_texts == 3


def test_changing_the_embedding_model_rebuilds_the_cache(sop_dir, monkeypatch):
    _search(CountingEmbedder())
    monkeypatch.setattr(config, "EMBED_MODEL", "fake-embed-b")

    other_model = CountingEmbedder()
    _search(other_model)

    assert other_model.encoded_texts == 3
