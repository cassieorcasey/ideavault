"""Inti ideavault: aturan konversi ide ke markdown.

Murni dan deterministik: tanpa I/O, tanpa jam, hanya pustaka standar (Python 3.9+).
Dipakai CLI `idea.py` dan juga dijalankan di browser lewat Pyodide.
"""
import json
import re
from typing import Dict, List, Optional, Sequence, Set, Tuple, Union

# tag diawali huruf/angka; tanda hubung boleh di tengah tetapi tidak di ujung
TAG_RE = re.compile(r"(?<!\S)#(\w+(?:-\w+)*)")

Branch = Tuple[str, str]  # (kode, nama); urutan daftar = urutan di markdown
DEFAULT_BRANCHES: Tuple[Branch, ...] = (
    ("t", "Tujuan"),
    ("l", "Langkah"),
    ("?", "Pertanyaan terbuka"),
)
OTHER_NAME = "Lain-lain"

# "//" sesudah titik dua berarti URL, bukan kode
CODE_RE = re.compile(r"([^\s:]+):(?!//)(.*)")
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


def parse_branch_list(content: str) -> Tuple[List[Branch], List[str]]:
    """Urai isi cabang.txt (`kode: Nama` per baris) jadi (cabang, peringatan).

    Baris rusak dan kode kembar (tak peka huruf, yang pertama menang) dilewati
    dan dilaporkan; baris kosong diabaikan.
    """
    branches: List[Branch] = []
    warnings: List[str] = []
    seen: Dict[str, int] = {}
    for number, line in enumerate(content.lstrip("﻿").splitlines(), 1):
        if not line.strip():
            continue
        code, colon, name = (part.strip() for part in line.partition(":"))
        if not colon:
            problem = "tidak ada titik dua"
        elif not code:
            problem = "kode kosong"
        elif len(code.split()) > 1:
            problem = "kode harus satu kata"
        elif not name:
            problem = "nama kosong"
        elif code.casefold() in seen:
            problem = f"kode kembar '{code}', sudah dipakai di baris {seen[code.casefold()]}"
        else:
            seen[code.casefold()] = number
            branches.append((code, name))
            continue
        warnings.append(f"baris {number} diabaikan: {problem}")
    return branches, warnings


def parse_branches(text: str, branches: Sequence[Branch]) -> Dict:
    """Urai teks ide jadi pohon: {"idea", "mindmap", "sections"}.

    Tiap bagian {"code", "name", "nodes"}, tiap simpul {"text", "children"}.
    `mindmap` benar bila ada baris badan tak menjorok berkode terdaftar.

    Aturan:
    - baris tak menjorok (indentasi < 2): berkode terdaftar masuk cabangnya,
      selain itu masuk "Lain-lain" apa adanya
    - baris menjorok (tab = 2 spasi) jadi anak baris sebelumnya yang lebih kiri;
      kode terdaftar di depannya dibuang
    - baris tanpa teks tidak jadi simpul, anaknya naik satu tingkat
    - bila ada baris tak menjorok "## Nama", catatan memakai cabang dari badan:
      kode global tidak berlaku, baris sesudah "## Nama" masuk cabang itu sampai
      "## " berikutnya, baris sebelum "##" pertama masuk "Lain-lain"; nama kembar
      (tak peka huruf) digabung
    """
    title, lines = _split(text)

    sections: List[Dict] = []
    by_name: Dict[str, Dict] = {}
    by_code: Dict[str, Dict] = {}

    def section_for(code: Optional[str], name: str) -> Dict:
        if name not in by_name:
            by_name[name] = {"code": code, "name": name, "nodes": []}
            sections.append(by_name[name])
        return by_name[name]

    def width_of(line: str) -> int:
        indent = line[: len(line) - len(line.lstrip(" \t"))]
        return len(indent.replace("\t", "  "))

    def heading(line: str) -> Optional[str]:
        found = HEADING_RE.fullmatch(line.strip()) if width_of(line) < 2 else None
        return found[1].strip() if found else None

    # cabang ditulis di badan (## Nama) menggantikan kode global untuk catatan ini
    headed = any(heading(line) for line in lines)
    if not headed:
        for code, name in branches:
            by_code.setdefault(code.casefold(), section_for(code, name))
    other = section_for(None, OTHER_NAME)
    by_heading: Dict[str, Dict] = {OTHER_NAME.casefold(): other}
    current = other

    def match_code(line: str) -> Optional[Tuple[Dict, str]]:
        found = CODE_RE.fullmatch(line)
        if found and found[1].casefold() in by_code:
            return by_code[found[1].casefold()], found[2].strip()
        return None

    mindmap = headed
    stack: List[Tuple[int, List[Dict]]] = []  # (indentasi, tempat anak baris itu)
    for line in lines:
        content = line.strip()
        if not content:
            continue
        width = width_of(line)
        name = heading(line) if headed else None
        if name:
            key = name.casefold()
            if key not in by_heading:
                by_heading[key] = {"code": None, "name": name, "nodes": []}
                sections.insert(len(sections) - 1, by_heading[key])  # Lain-lain tetap terakhir
            current, stack = by_heading[key], []
            continue
        if width < 2:
            found = match_code(content)
            mindmap = mindmap or found is not None
            section, content = found or (current, content)
            width, stack, parent = 0, [], section["nodes"]
        else:
            content = MARKER_RE.sub("", content)
            found = match_code(content)
            if found:
                content = found[1]
            while stack and stack[-1][0] >= width:
                stack.pop()
            parent = stack[-1][1] if stack else current["nodes"]
        content = MARKER_RE.sub("", content)
        if content:
            node = {"text": content, "children": []}
            parent.append(node)
            parent = node["children"]
        stack.append((width, parent))

    if headed:  # "##" tanpa isi apa pun: tetap catatan polos agar teksnya tidak hilang
        mindmap = any(s["nodes"] for s in sections)
    return {"idea": title, "mindmap": mindmap, "sections": [s for s in sections if s["nodes"]]}


def _list_lines(nodes: List[Dict], depth: int = 0) -> List[str]:
    lines: List[str] = []
    for node in nodes:
        lines.append(f"{'  ' * depth}- {node['text']}")
        lines.extend(_list_lines(node["children"], depth + 1))
    return lines


def render_note(
    text: str, created: str, branches: Optional[Sequence[Branch]] = None
) -> Dict[str, Union[str, List[str]]]:
    """Ubah teks ide jadi catatan. `created` berformat YYYY-MM-DDTHH:MM.

    Aturan:
    - baris pertama = judul (tag #xxx dibuang dari judul)
    - semua #tag di teks masuk ke frontmatter, terurut dan unik
    - baris sisanya jadi isi apa adanya
    - kecuali `branches` diberikan dan teksnya mind map (lihat parse_branches):
      isinya satu bagian "## Nama" berisi daftar bertingkat per cabang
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
    tree = parse_branches(text, branches) if branches else None
    if tree and tree["mindmap"]:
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
