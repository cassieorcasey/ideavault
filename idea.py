#!/usr/bin/env python3
"""idea: tangkap ide cepat, lalu ubah jadi markdown.

Pakai:
    python idea.py add "ide baru #app #python"   # tangkap
    python idea.py list                          # lihat yang belum dikonversi
    python idea.py convert                       # inbox -> file .md
    python idea.py list --md                     # lihat catatan markdown
    python idea.py edit 2                        # edit ide nomor 2 di inbox
    python idea.py edit 2026-11-30-rapat         # edit catatan (potongan nama)

Folder data: env IDEA_DIR, default ~/ideas
    inbox.jsonl   catatan mentah (satu ide per baris)
    cabang.txt    opsional: cabang mind map, satu "kode: Nama" per baris
    md/           hasil markdown

Editor: env VISUAL, lalu EDITOR; bila kosong notepad (Windows) atau nano.
"""
import argparse
import json
import os
import shlex
import stat
import subprocess
import sys
import tempfile
import time
from datetime import datetime
from pathlib import Path
from typing import Callable, List, Mapping

from ideavault.core import (
    DEFAULT_BRANCHES,
    Branch,
    parse_branch_list,
    read_meta,
    render_note,
    unique_name,
)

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


class BranchFileError(Exception):
    """cabang.txt ada tetapi tidak bisa dipakai."""


def load_branches(root: Path) -> tuple[list[Branch], list[str]]:
    """(cabang, peringatan) dari root/cabang.txt; cabang bawaan bila file tidak ada."""
    try:
        content = (root / "cabang.txt").read_text(encoding="utf-8-sig")
    except FileNotFoundError:
        return list(DEFAULT_BRANCHES), []
    except (OSError, UnicodeError) as error:
        raise BranchFileError(f"cabang.txt tidak bisa dibaca: {error}") from error
    branches, warnings = parse_branch_list(content)
    warnings = [f"cabang.txt {w}" for w in warnings]
    if not branches:
        reasons = warnings or ["cabang.txt kosong."]
        raise BranchFileError("\n".join(reasons + ["Tidak ada cabang yang sah di cabang.txt."]))
    return branches, warnings


def convert() -> None:
    entries = load()
    if not entries:
        print("Inbox kosong.")
        return
    # dimuat sebelum menulis apa pun: convert mengosongkan inbox dan tidak bisa dibatalkan
    try:
        branches, warnings = load_branches(ROOT)
    except BranchFileError as error:
        sys.exit(f"{error}\nBatal, inbox tidak diubah. Perbaiki atau hapus {ROOT / 'cabang.txt'}.")
    for warning in warnings:
        print(f"Peringatan: {warning}", file=sys.stderr)
    OUT.mkdir(parents=True, exist_ok=True)
    # nama yang sudah ada di folder, ditambah yang dipakai di proses ini: tidak pernah menimpa
    taken = {p.name for p in OUT.glob("*.md")}
    for entry in entries:
        note = render_note(entry["text"], entry["ts"], branches)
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


def list_notes() -> None:
    """Nama catatan di md/, terbaru dulu (nama diawali tanggal dan jam)."""
    names = sorted((p.name for p in OUT.glob("*.md")), reverse=True) if OUT.is_dir() else []
    if not names:
        print("Belum ada catatan.")
    for name in names:
        print(name)


# ---- edit ----

def atomic_write(path: Path, text: str) -> None:
    """Tulis lewat berkas sementara di folder yang sama lalu os.replace: berkas lama utuh bila gagal."""
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=f".{path.name}.", suffix=".tmp")
    try:
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(text)
            f.flush()
            os.fsync(f.fileno())
        if path.exists():
            # mkstemp memberi hak 0600 di POSIX; berkas yang diganti tetap memakai hak lamanya
            os.chmod(tmp, stat.S_IMODE(path.stat().st_mode))
        os.replace(tmp, path)
    except BaseException:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def editor_command(env: Mapping[str, str], os_name: str) -> List[str]:
    """Perintah editor: VISUAL, lalu EDITOR, lalu notepad (Windows) atau nano."""
    for key in ("VISUAL", "EDITOR"):
        value = env.get(key, "")
        if value.strip():
            if os_name != "nt":
                return shlex.split(value)
            # Windows: backslash tetap utuh; kutip pembungkus path dibuang
            return [t[1:-1] if len(t) > 1 and t[0] == t[-1] == '"' else t for t in shlex.split(value, posix=False)]
    return ["notepad"] if os_name == "nt" else ["nano"]


QUICK_EXIT = 1.0  # detik; editor yang selesai lebih cepat tanpa perubahan dicurigai tidak menunggu


def run_editor(initial: str) -> str:
    """Buka `initial` di editor lewat berkas sementara .txt; kembalikan isi setelah editor ditutup."""
    fd, path = tempfile.mkstemp(prefix="ide-", suffix=".txt")
    try:
        # ditutup sebelum editor dibuka: di Windows berkas yang masih terbuka bisa terkunci
        with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
            f.write(initial)
        cmd = editor_command(os.environ, os.name)
        started = time.monotonic()
        try:
            result = subprocess.run(cmd + [path])
        except OSError as error:
            raise RuntimeError(f"Editor '{cmd[0]}' tidak bisa dijalankan ({error}). Atur env VISUAL atau EDITOR.") from error
        elapsed = time.monotonic() - started
        if result.returncode != 0:
            raise RuntimeError(f"Editor '{cmd[0]}' keluar dengan kode {result.returncode}; tidak ada yang diubah. Periksa env VISUAL atau EDITOR.")
        with open(path, encoding="utf-8-sig") as f:
            text = f.read()
        if elapsed < QUICK_EXIT and text == initial:
            # Notepad Windows 11 (dan editor lain) bisa membuka berkas sebagai tab di jendela yang
            # sudah ada lalu langsung keluar; tanpa ini suntingan yang belum diketik dianggap selesai
            raise RuntimeError(
                f"Editor '{cmd[0]}' tertutup dalam {elapsed:.1f} detik tanpa perubahan; mungkin berkas "
                "terbuka sebagai tab di jendela yang sudah ada (Notepad Windows 11). Tutup jendela editor itu "
                "lalu coba lagi, atau atur env VISUAL atau EDITOR ke editor yang menunggu sampai ditutup."
            )
        return text
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _clean(text: str) -> str:
    """Teks hasil editor: akhir baris jadi \\n, spasi di ujung dibuang."""
    return text.replace("\r\n", "\n").replace("\r", "\n").strip()


def resolve_note(query: str) -> Path:
    """Catatan di md/: nama persis (dengan atau tanpa .md), atau potongan nama yang unik."""
    names = sorted(p.name for p in OUT.glob("*.md")) if OUT.is_dir() else []
    if not names:
        raise LookupError(f"Belum ada catatan di {OUT}.")
    for exact in (query, f"{query}.md"):
        if exact in names:
            return OUT / exact
    found = [n for n in names if query.casefold() in n.casefold()]
    if len(found) == 1:
        return OUT / found[0]
    if not found:
        raise LookupError(f"Tidak ada catatan yang namanya memuat '{query}'. Lihat daftarnya: python idea.py list --md")
    listed = "\n".join(f"  {n}" for n in found)
    raise LookupError(f"'{query}' cocok dengan {len(found)} catatan, pakai potongan nama yang lebih panjang:\n{listed}")


def edit_inbox(number: int, edit: Callable[[str], str]) -> bool:
    """Edit ide nomor `number` (mulai 1, seperti `list`). False bila tidak ada perubahan."""
    entries = load()
    if not 1 <= number <= len(entries):
        span = f"1 sampai {len(entries)}" if entries else "tidak ada (inbox kosong)"
        raise LookupError(
            f"Tidak ada ide nomor {number} di inbox; nomor yang ada: {span}.\n"
            "Untuk mengedit catatan, pakai potongan nama yang memuat tanda hubung, mis. 2026-11-30."
        )
    entry = entries[number - 1]
    text = _clean(edit(entry["text"]))
    if not text or text == _clean(entry["text"]):
        return False
    entry["text"] = text
    atomic_write(INBOX, "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries))
    return True


def edit_note(query: str, edit: Callable[[str], str], confirm: Callable[[str], bool]) -> bool:
    """Edit teks asli catatan lalu render ulang ke berkas yang sama. False bila tidak ada perubahan."""
    # cabang dimuat sebelum editor dibuka: cabang.txt rusak tidak menyia-nyiakan suntingan
    branches, warnings = load_branches(ROOT)
    for warning in warnings:
        print(f"Peringatan: {warning}", file=sys.stderr)
    path = resolve_note(query)
    current = path.read_bytes().decode("utf-8-sig").replace("\r\n", "\n")
    meta = read_meta(current)
    if meta is None:
        raise ValueError(
            f"{path.name} tidak menyimpan teks asli (source); mungkin dibuat sebelum fitur edit. "
            "Edit langsung di berkas."
        )
    text = _clean(edit(meta["source"]))
    if not text or text == _clean(meta["source"]):
        return False
    if current != render_note(meta["source"], meta["created"], branches)["markdown"]:
        message = (
            f"Isi {path.name} berbeda dari hasil render teks aslinya "
            "(diubah manual atau cabang.txt berubah); perubahan itu akan hilang. Timpa?"
        )
        if not confirm(message):
            return False
    atomic_write(path, render_note(text, meta["created"], branches)["markdown"])
    return True


def _ask(message: str) -> bool:
    try:
        return input(f"{message} [y/N] ").strip().lower() in ("y", "ya")
    except EOFError:
        return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Tangkap ide cepat, ubah ke markdown.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p_add = sub.add_parser("add", help="tambah ide (atau pipe via stdin)")
    p_add.add_argument("text", nargs="*")
    p_list = sub.add_parser("list", help="lihat inbox")
    p_list.add_argument("--md", action="store_true", help="lihat catatan markdown")
    sub.add_parser("convert", help="konversi inbox ke markdown")
    p_edit = sub.add_parser("edit", help="edit ide (nomor) atau catatan (potongan nama)")
    p_edit.add_argument("target")
    args = parser.parse_args()

    if args.cmd == "add":
        text = " ".join(args.text) if args.text else sys.stdin.read()
        if not text.strip():
            sys.exit("Ide kosong.")
        add(text)
    elif args.cmd == "list":
        if args.md:
            list_notes()
        else:
            list_inbox()
    elif args.cmd == "edit":
        try:
            if args.target.isdecimal():
                changed = edit_inbox(int(args.target), run_editor)
                done = f"Ide {args.target} diubah."
            else:
                changed = edit_note(args.target, run_editor, _ask)
                done = f"Catatan {resolve_note(args.target).name} diperbarui." if changed else ""
        except BranchFileError as error:
            sys.exit(f"{error}\nBatal, tidak ada yang diubah. Perbaiki atau hapus {ROOT / 'cabang.txt'}.")
        except (LookupError, ValueError, RuntimeError) as error:
            sys.exit(str(error))
        print(done if changed else "Tidak ada perubahan.")
    else:
        convert()


if __name__ == "__main__":
    main()
