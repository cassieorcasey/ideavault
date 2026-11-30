"""Inti ideavault: aturan konversi ide ke markdown.

Murni dan deterministik: tanpa I/O, tanpa jam, hanya pustaka standar (Python 3.9+).
Dipakai CLI `idea.py` dan juga dijalankan di browser lewat Pyodide.
"""
import json
import re
from typing import Dict, List, Set, Union

# tag diawali huruf/angka; tanda hubung boleh di tengah tetapi tidak di ujung
TAG_RE = re.compile(r"(?<!\S)#(\w+(?:-\w+)*)")


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:40] or "ide"


def render_note(text: str, created: str) -> Dict[str, Union[str, List[str]]]:
    """Ubah teks ide jadi catatan. `created` berformat YYYY-MM-DDTHH:MM.

    Aturan:
    - baris pertama = judul (tag #xxx dibuang dari judul)
    - semua #tag di teks masuk ke frontmatter, terurut dan unik
    - baris sisanya jadi isi apa adanya
    - judul di frontmatter selalu di-quote (string JSON = string YAML yang valid)
    """
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    first, *rest = text.splitlines() or [""]
    tags = sorted(set(TAG_RE.findall(text)))
    title = TAG_RE.sub("", first).strip() or "Tanpa judul"
    day, clock = created[:10], created[11:16]

    md = (
        "---\n"
        f"title: {json.dumps(title, ensure_ascii=False)}\n"
        f"created: {day} {clock}\n"
        f"tags: [{', '.join(tags)}]\n"
        "---\n\n"
        f"# {title}\n"
    )
    body = "\n".join(rest).strip()
    if body:
        md += f"\n{body}\n"

    name = f"{day}-{clock.replace(':', '')}-{slugify(title)}.md"
    return {"name": name, "markdown": md, "title": title, "tags": tags}


def unique_name(name: str, taken: Set[str]) -> str:
    """Nama yang belum ada di `taken`: a.md -> a-2.md -> a-3.md. Stem tidak pernah dipotong."""
    if name not in taken:
        return name
    stem = name[:-3] if name.endswith(".md") else name
    n = 2
    while f"{stem}-{n}.md" in taken:
        n += 1
    return f"{stem}-{n}.md"
