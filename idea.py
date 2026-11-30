#!/usr/bin/env python3
"""idea: tangkap ide cepat, lalu ubah jadi markdown.

Pakai:
    python idea.py add "ide baru #app #python"   # tangkap
    python idea.py list                          # lihat yang belum dikonversi
    python idea.py convert                       # inbox -> file .md

Folder data: env IDEA_DIR, default ~/ideas
    inbox.jsonl   catatan mentah (satu ide per baris)
    md/           hasil markdown
"""
import argparse
import json
import os
import re
import sys
from datetime import datetime
from pathlib import Path

ROOT = Path(os.environ.get("IDEA_DIR", Path.home() / "ideas"))
INBOX = ROOT / "inbox.jsonl"
OUT = ROOT / "md"

TAG_RE = re.compile(r"(?<!\S)#(\w+)")


def add(text: str) -> None:
    """Simpan ide mentah beserta timestamp."""
    ROOT.mkdir(parents=True, exist_ok=True)
    entry = {"ts": datetime.now().isoformat(timespec="minutes"), "text": text.strip()}
    with INBOX.open("a", encoding="utf-8") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    print(f"Tersimpan: {entry['text'][:60]}")


def load() -> list[dict]:
    if not INBOX.exists():
        return []
    lines = INBOX.read_text(encoding="utf-8").splitlines()
    return [json.loads(line) for line in lines if line.strip()]


def slugify(text: str) -> str:
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    return slug[:40] or "ide"


def to_markdown(entry: dict) -> tuple[str, str]:
    """Return (nama_file, isi_markdown). Aturan:
    - baris pertama = judul (tag #xxx dibuang dari judul)
    - semua #tag di teks masuk ke frontmatter
    - baris sisanya jadi isi apa adanya
    """
    first, *rest = entry["text"].splitlines()
    tags = sorted(set(TAG_RE.findall(entry["text"])))
    title = TAG_RE.sub("", first).strip() or "Tanpa judul"
    created = datetime.fromisoformat(entry["ts"])

    md = (
        "---\n"
        f"title: {title}\n"
        f"created: {created:%Y-%m-%d %H:%M}\n"
        f"tags: [{', '.join(tags)}]\n"
        "---\n\n"
        f"# {title}\n"
    )
    body = "\n".join(rest).strip()
    if body:
        md += f"\n{body}\n"

    name = f"{created:%Y-%m-%d-%H%M}-{slugify(title)}.md"
    return name, md


def convert() -> None:
    entries = load()
    if not entries:
        print("Inbox kosong.")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    for entry in entries:
        name, md = to_markdown(entry)
        path = OUT / name
        n = 2
        while path.exists():  # hindari menimpa file
            path = OUT / f"{path.stem.rstrip('-0123456789')}-{n}.md"
            n += 1
        path.write_text(md, encoding="utf-8")
        print(f"-> {path}")
    INBOX.write_text("", encoding="utf-8")  # inbox dikosongkan setelah sukses
    print(f"{len(entries)} ide dikonversi.")


def list_inbox() -> None:
    entries = load()
    if not entries:
        print("Inbox kosong.")
    for i, e in enumerate(entries, 1):
        print(f"{i}. [{e['ts']}] {e['text'].splitlines()[0]}")


def main() -> None:
    parser = argparse.ArgumentParser(description="Tangkap ide cepat, ubah ke markdown.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_add = sub.add_parser("add", help="tambah ide (atau pipe via stdin)")
    p_add.add_argument("text", nargs="*")
    sub.add_parser("list", help="lihat inbox")
    sub.add_parser("convert", help="konversi inbox ke markdown")
    args = parser.parse_args()

    if args.cmd == "add":
        text = " ".join(args.text) if args.text else sys.stdin.read()
        if not text.strip():
            sys.exit("Ide kosong.")
        add(text)
    elif args.cmd == "list":
        list_inbox()
    else:
        convert()


if __name__ == "__main__":
    main()
