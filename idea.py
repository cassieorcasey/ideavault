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
import sys
from datetime import datetime
from pathlib import Path

from ideavault.core import render_note, unique_name

ROOT = Path(os.environ.get("IDEA_DIR", Path.home() / "ideas"))
INBOX = ROOT / "inbox.jsonl"
OUT = ROOT / "md"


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


def convert() -> None:
    entries = load()
    if not entries:
        print("Inbox kosong.")
        return
    OUT.mkdir(parents=True, exist_ok=True)
    # nama yang sudah ada di folder, ditambah yang dipakai di proses ini: tidak pernah menimpa
    taken = {p.name for p in OUT.glob("*.md")}
    for entry in entries:
        note = render_note(entry["text"], entry["ts"])
        name = unique_name(note["name"], taken)
        taken.add(name)
        path = OUT / name
        with path.open("x", encoding="utf-8", newline="\n") as f:  # "x": gagal bila file sudah ada
            f.write(note["markdown"])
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
