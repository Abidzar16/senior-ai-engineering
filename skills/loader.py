"""Memuat skill dari folder skills/<nama>/SKILL.md.

Agen hanya melihat nama dan deskripsi setiap skill di system prompt.
Isi lengkap dimuat lewat tool load_skill saat dibutuhkan, supaya prompt tetap pendek.
"""
import re

import config


def _parse(path):
    raw = path.read_text(encoding="utf-8")
    m = re.match(r"^---\n(.*?)\n---\n(.*)$", raw, re.DOTALL)
    meta = dict(line.split(":", 1) for line in m.group(1).splitlines() if ":" in line)
    return {k.strip(): v.strip() for k, v in meta.items()}, m.group(2).strip()


def list_skills() -> list[dict]:
    return [_parse(p)[0] for p in sorted(config.SKILLS_DIR.glob("*/SKILL.md"))]


def get_skill(name: str) -> str | None:
    for p in config.SKILLS_DIR.glob("*/SKILL.md"):
        meta, body = _parse(p)
        if meta.get("name") == name:
            return body
    return None
