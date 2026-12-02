# AGENTS.md

## Project

ideavault is a small Python CLI that captures ideas into a JSONL inbox and converts them into markdown files with frontmatter.

## Layout

- `ideavault/core.py`: pure conversion rules (`render_note`, `read_meta`, `parse_branches`, `import_markdown`, `unique_name`, `slugify`, `TAG_RE`); no I/O. Also loaded in the browser by cassandra-home through Pyodide.
- `idea.py`: thin CLI, file I/O only (including the editor and `atomic_write` for `edit`)
- `tests/test_core.py`, `tests/test_idea.py`: unit tests (`unittest`)
- `README.md`: usage, conversion rules, design decisions, limitations

## Commands

```
python idea.py add "your idea #tag"   # capture (or pipe text via stdin)
python idea.py list                   # show unconverted ideas
python idea.py convert                # inbox -> markdown files
python idea.py list --md              # show converted notes
python idea.py edit <n | name part>   # edit an inbox idea or a note in $VISUAL / $EDITOR
python -m unittest discover -s tests -v   # run tests
```

No build step and no dependencies to install.

## Conventions

- Python 3.9 or newer, standard library only.
- CLI messages, docstrings and comments are in Indonesian. The README is in English.
- Keep capture and convert separate: `add` only appends a line to `inbox.jsonl`; formatting happens in `convert`.
- Keep `ideavault/core.py` deterministic and free of I/O (no files, no clock).
- Never overwrite an existing markdown file. The one exception is `edit`, which re-renders a note from its `source` with `atomic_write` and asks before replacing a file that differs from that render. `convert` must never overwrite.
- When trying `edit`, point `VISUAL` at a scripted editor or the one you use, and keep `IDEA_DIR` on a temporary folder.
- When conversion rules change, update the tests and the README.

## Deploy dan dampak ke repo lain

`.github/workflows/pages.yml` menjalankan tes lalu menerbitkan `ideavault/__init__.py` dan `ideavault/core.py` ke `https://cassieorcasey.github.io/ideavault/py/ideavault/` setiap push ke `main`. Tool IdeaVault di `cassandra-home` (halaman `/tools/`) memuat berkas itu lewat Pyodide (`CORE_URL`, `CORE_FILES` di `src/tools/ideavault.ts`).

- Mengubah `render_note` atau `unique_name` langsung mengubah perilaku tool di cassandra-home setelah deploy. Jaga bentuk kembaliannya (`name`, `markdown`, `title`, `tags`) atau ubah kedua repo bersamaan.
- `render_note` menulis teks asli ide ke baris frontmatter `source` (dibaca lagi oleh `read_meta`), jadi catatan baru dari tool web juga membawa `source`. Render ulang `source` dengan `created` yang sama harus menghasilkan berkas yang identik.
- `render_note(text, created)` hanya menerima dua argumen; cabang mind map ditulis di teks sebagai `## Nama`. Tidak ada lagi kode cabang, `cabang.txt`, `DEFAULT_BRANCHES` atau `parse_branch_list`. `parse_branches(text)` mengembalikan bagian `{"name", "nodes"}`.
- Bila tanda tangan fungsi inti berubah, worker di cassandra-home ikut patah: halaman web memuat inti terbaru dari Pages. Push inti ini dulu, lalu cassandra-home secepatnya. Selama jeda itu tool web menampilkan "gagal dimuat" dan tidak mengubah data, lebih aman daripada worker baru yang diam-diam memakai inti lama.
- `import_markdown(markdown, filename, modified, max_source)` dipakai tool web lewat worker (pesan `import`) untuk mengunggah berkas `.md`. Jaga bentuk kembaliannya (`kind`, `name`, `markdown`, `title`, `tags`, `created`, `mindmap`, atau `kind: "skipped"` + `reason`). Tidak ada perintah CLI `import`. Saat fitur ini pertama dirilis: push ideavault dulu dan tunggu Pages terbit, baru cassandra-home; selama jeda tombol Unggah belum ada.
- Berkas inti baru harus ditambahkan satu per satu ke baris `cp` di workflow **dan** ke `CORE_FILES` di cassandra-home.
- Inti tetap bebas I/O dan hanya pustaka standar: Pyodide tidak memasang paket tambahan.

## Safety

Data defaults to `~/ideas`, which may hold real notes, and `convert` empties the inbox with no undo. When trying the CLI, set `IDEA_DIR` to a temporary folder first.

```
# PowerShell
$env:IDEA_DIR = "$env:TEMP\ideavault-dev"

# bash
export IDEA_DIR="$(mktemp -d)"
```

## Git: commit & push (wajib)

Berlaku untuk semua agent dan semua perubahan, sekecil apa pun.

1. **Sebelum commit & push, tanya dulu** ke pengguna: mau commit & push sendiri, atau agent yang melakukannya? Tunggu jawabannya.
2. Bila pengguna memilih sendiri: jangan jalankan `git commit` atau `git push`. Cukup sebutkan file yang berubah.
3. Bila agent yang melakukannya: **tanya lagi mau diisi apa pesan commit-nya**, lalu pakai pesan itu persis. Jangan mengarang pesan, dan jangan commit sebelum dijawab.
4. Persetujuan hanya berlaku untuk commit & push saat itu. Untuk perubahan berikutnya, tanya lagi.

### Identitas (bila agent yang commit & push)

Author **dan** committer harus `cassieorcasey <sheishirorakki@gmail.com>`. Atur di repo ini (tanpa `--global`):

```bash
git config user.name "cassieorcasey"
git config user.email "sheishirorakki@gmail.com"
git commit -m "<pesan dari pengguna>"
git log -1 --format='%an <%ae> | %cn <%ce>'
```

Variabel lingkungan `GIT_AUTHOR_*` dan `GIT_COMMITTER_*` mengalahkan `git config`. Bila `git log` menampilkan identitas lain, hapus variabel itu, jalankan `git commit --amend --reset-author --no-edit` pada commit yang belum di-push, lalu periksa lagi sebelum push.

### Verifikasi lewat API GitHub (wajib, setelah push)

Jalankan untuk setiap commit yang baru di-push (ganti `HEAD` dengan SHA lain bila lebih dari satu):

```bash
gh api "repos/cassieorcasey/ideavault/commits/$(git rev-parse HEAD)" --jq '[.author.login, .committer.login, .commit.author.email, .commit.committer.email]'
```

Hasil yang benar:

```json
["cassieorcasey","cassieorcasey","sheishirorakki@gmail.com","sheishirorakki@gmail.com"]
```

`author.login` harus `cassieorcasey` (id akun 217584528). Tanpa `gh`, pakai `GET https://api.github.com/repos/cassieorcasey/ideavault/commits/<sha>` (repo privat perlu autentikasi) atau tool `get_commit` bila tersedia.

Laporkan hasilnya ke pengguna. Bila tidak cocok, atau API tidak bisa diakses, katakan apa adanya dan jangan menyebutnya terverifikasi. Jangan rewrite history atau force push tanpa izin.
