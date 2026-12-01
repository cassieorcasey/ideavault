"""Inti ideavault: aturan konversi ide ke markdown.

Murni dan deterministik: tanpa I/O, tanpa jam, hanya pustaka standar (Python 3.9+).
Dipakai CLI `idea.py` dan juga dijalankan di browser lewat Pyodide.
"""
import json
import re
from typing import Dict, List, Optional, Set, Tuple, Union

# tag diawali huruf/angka; tanda hubung boleh di tengah tetapi tidak di ujung
TAG_RE = re.compile(r"(?<!\S)#(\w+(?:-\w+)*)")

OTHER_NAME = "Lain-lain"
HEADING_RE = re.compile(r"##\s+(\S.*)")  # cabang di badan: "## Nama"
MARKER_RE = re.compile(r"^[-*+](?:\s+|$)")  # penanda daftar markdown di awal teks


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:40] or "ide"


def _normalize(text: str) -> str:
    """Akhir baris Windows dan Mac lama menjadi \\n."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


# pemisah baris Unicode yang tidak di-escape json.dumps tetapi memutus baris di YAML
_LINE_SEPARATORS = {"\u0085": "\\u0085", " ": "\\u2028", " ": "\\u2029"}


def _one_line_json(text: str) -> str:
    """String JSON (= string YAML valid) yang pasti satu baris."""
    out = json.dumps(text, ensure_ascii=False)
    for raw, escaped in _LINE_SEPARATORS.items():
        out = out.replace(raw, escaped)
    return out


CREATED_RE = re.compile(r"(\d{4}-\d{2}-\d{2}) (\d{2}:\d{2})")


def read_meta(markdown: str) -> Optional[Dict[str, str]]:
    """{"created": "YYYY-MM-DDTHH:MM", "source": teks asli} dari frontmatter di awal catatan.

    None bila tidak ada frontmatter, `created` atau `source` tidak ada, atau JSON
    `source` rusak. Hanya baris di dalam frontmatter yang dibaca.
    """
    lines = _normalize(markdown).split("\n")
    if lines[0] != "---" or "---" not in lines[1:]:
        return None
    fields: Dict[str, str] = {}
    for line in lines[1 : lines.index("---", 1)]:
        key, colon, value = line.partition(":")
        if colon:
            fields.setdefault(key.strip(), value.strip())
    created = CREATED_RE.fullmatch(fields.get("created", ""))
    if not created or "source" not in fields:
        return None
    try:
        source = json.loads(fields["source"])
    except ValueError:
        return None
    if not isinstance(source, str):
        return None
    return {"created": f"{created[1]}T{created[2]}", "source": source}


def _split(text: str) -> Tuple[str, List[str]]:
    """(judul, baris badan). Akhir baris Windows dan Mac lama dinormalkan."""
    first, *rest = _normalize(text).splitlines() or [""]
    return TAG_RE.sub("", first).strip() or "Tanpa judul", rest


def _width(line: str) -> int:
    indent = line[: len(line) - len(line.lstrip(" \t"))]
    return len(indent.replace("\t", "  "))


def _heading(line: str) -> Optional[str]:
    found = HEADING_RE.fullmatch(line.strip()) if _width(line) < 2 else None
    return found[1].strip() if found else None


def parse_branches(text: str) -> Dict:
    """Urai teks ide jadi pohon: {"idea", "mindmap", "sections"}.

    Tiap bagian {"name", "nodes"}, tiap simpul {"text", "children"}.
    `mindmap` benar bila ada baris "## Nama" yang punya isi.

    Aturan:
    - baris tak menjorok (indentasi < 2) "## Nama" membuka cabang; baris sesudahnya
      masuk cabang itu sampai "## " berikutnya; nama kembar (tak peka huruf) digabung
    - baris sebelum "##" pertama masuk "Lain-lain" (selalu bagian terakhir)
    - baris menjorok (tab = 2 spasi) jadi anak baris sebelumnya yang lebih kiri
    - baris tanpa teks tidak jadi simpul, anaknya naik satu tingkat
    """
    title, lines = _split(text)

    other = {"name": OTHER_NAME, "nodes": []}
    sections: List[Dict] = [other]
    by_name: Dict[str, Dict] = {OTHER_NAME.casefold(): other}
    current = other

    stack: List[Tuple[int, List[Dict]]] = []  # (indentasi, tempat anak baris itu)
    for line in lines:
        content = line.strip()
        if not content:
            continue
        name = _heading(line)
        if name:
            key = name.casefold()
            if key not in by_name:
                by_name[key] = {"name": name, "nodes": []}
                sections.insert(len(sections) - 1, by_name[key])
            current, stack = by_name[key], []
            continue
        width = _width(line)
        if width < 2:
            width, stack, parent = 0, [], current["nodes"]
        else:
            while stack and stack[-1][0] >= width:
                stack.pop()
            parent = stack[-1][1] if stack else current["nodes"]
        content = MARKER_RE.sub("", content)
        if content:
            node = {"text": content, "children": []}
            parent.append(node)
            parent = node["children"]
        stack.append((width, parent))

    # tanpa "##" berisi, catatan tetap polos (badan apa adanya)
    mindmap = any(s["nodes"] for s in sections if s is not other)
    return {"idea": title, "mindmap": mindmap, "sections": [s for s in sections if s["nodes"]]}


def _list_lines(nodes: List[Dict], depth: int = 0) -> List[str]:
    lines: List[str] = []
    for node in nodes:
        lines.append(f"{'  ' * depth}- {node['text']}")
        lines.extend(_list_lines(node["children"], depth + 1))
    return lines


def render_note(text: str, created: str) -> Dict[str, Union[str, List[str]]]:
    """Ubah teks ide jadi catatan. `created` berformat YYYY-MM-DDTHH:MM.

    Aturan:
    - baris pertama = judul (tag #xxx dibuang dari judul)
    - semua #tag di teks masuk ke frontmatter, terurut dan unik
    - baris sisanya jadi isi apa adanya
    - kecuali teksnya mind map (lihat parse_branches): isinya satu bagian
      "## Nama" berisi daftar bertingkat per cabang
    - judul di frontmatter selalu di-quote (string JSON = string YAML yang valid)
    - teks asli (akhir baris dinormalkan, tanpa strip) disimpan di baris `source`,
      supaya catatan bisa dirender ulang; baca kembali dengan read_meta
    """
    text = _normalize(text)
    title, rest = _split(text)
    tags = sorted(set(TAG_RE.findall(text)))
    day, clock = created[:10], created[11:16]

    md = (
        "---\n"
        f"title: {json.dumps(title, ensure_ascii=False)}\n"
        f"created: {day} {clock}\n"
        f"tags: [{', '.join(tags)}]\n"
        f"source: {_one_line_json(text)}\n"
        "---\n\n"
        f"# {title}\n"
    )
    tree = parse_branches(text)
    if tree["mindmap"]:
        body = "\n\n".join(
            f"## {s['name']}\n\n" + "\n".join(_list_lines(s["nodes"])) for s in tree["sections"]
        )
    else:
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
