# ideavault

A small Python CLI that captures ideas as one-line notes and converts them into markdown files with frontmatter. Standard library only.

## Example

```
$ python idea.py add "Tool tangkap ide #cassandra #python"
$ printf 'Ide dua\n- poin a\n- poin b #tag3' | python idea.py add
$ python idea.py list
1. [2026-11-30T13:58] Tool tangkap ide #cassandra #python
2. [2026-11-30T13:58] Ide dua
$ python idea.py convert
-> ~/ideas/md/2026-11-30-1358-tool-tangkap-ide.md
-> ~/ideas/md/2026-11-30-1358-ide-dua.md
2 ide dikonversi.
```

`2026-11-30-1358-ide-dua.md`:

```markdown
---
title: "Ide dua"
created: 2026-11-30 13:58
tags: [tag3]
source: "Ide dua\n- poin a\n- poin b #tag3"
---

# Ide dua

- poin a
- poin b #tag3
```

## Install

Python 3.9 or newer. No dependencies.

Windows (PowerShell):

```powershell
git clone https://github.com/cassieorcasey/ideavault.git
cd ideavault
python idea.py add "first idea #test"
```

macOS / Linux:

```bash
git clone https://github.com/cassieorcasey/ideavault.git
cd ideavault
python3 idea.py add "first idea #test"
```

## Run

```
python idea.py add "your idea #tag"   # capture (or pipe text via stdin)
python idea.py list                   # show unconverted ideas
python idea.py convert                # inbox -> markdown files
```

Data lives in `~/ideas` by default. Set `IDEA_DIR` to use another folder.

```
$IDEA_DIR/
  inbox.jsonl   raw captures, one idea per line
  cabang.txt    optional: your mind map branches
  md/           converted markdown files
```

## Mind map notes

Prefix a line with a branch code and the note becomes a tree:

```
Aplikasi kebiasaan harian
t: konsisten 30 hari
l: tentukan 3 kebiasaan
  pilih tempat catat
?: pengingat atau tidak?
```

`convert` turns it into this body (after the frontmatter):

```markdown
# Aplikasi kebiasaan harian

## Tujuan

- konsisten 30 hari

## Langkah

- tentukan 3 kebiasaan
  - pilih tempat catat

## Pertanyaan terbuka

- pengingat atau tidak?
```

Without `cabang.txt` the branches are `t: Tujuan`, `l: Langkah` and `?: Pertanyaan terbuka`. To use your own, write one `code: Name` per line (UTF-8); the line order is the section order. One list applies to all ideas.

- Broken lines and duplicate codes (the first one wins) are skipped with a warning.
- If the file exists but has no valid line, or cannot be read, `convert` stops and leaves the inbox untouched.

Rules:

- A note becomes a mind map only if at least one unindented line after the title starts with a listed code. Every other note is converted as a plain note.
- A code is the text before the first colon, without spaces, case-insensitive. A colon followed by `//` is never a code, so URLs stay intact.
- An unindented line without a listed code goes, unchanged, to a final `Lain-lain` section.
- A line indented by 2 or more spaces (a tab counts as 2) is a child of the nearest line above that is indented less. A listed code on it is removed; it stays under its parent.
- A code with no text adds no item; the indented lines below it move up one level.
- Blank lines are ignored, and a leading `-`, `*` or `+` list marker is dropped.
- Branches that share a name are merged into one section.

## Conversion rules

- The first line becomes the title; `#tags` are removed from it. An empty title becomes `Tanpa judul`.
- The frontmatter title is always quoted (a JSON string, which is valid YAML), so titles with `:`, `"` or `#` stay readable by note apps.
- Every `#tag` in the text goes into the `tags` frontmatter field, sorted and without duplicates.
- The original text is kept in the `source` frontmatter field as a one-line JSON string (line endings become `\n`; the Unicode line separators U+0085, U+2028 and U+2029 are escaped). Rendering `source` again with the same `created` time and branches gives the same file.
- In a plain note (see Mind map notes) the remaining lines are kept as the body, unchanged. Windows line endings (`\r\n`) become `\n`.
- File names follow `YYYY-MM-DD-HHMM-title-slug.md`. An existing file is never overwritten; `-2`, `-3`, … is appended to the whole name instead (`ide-2.md` becomes `ide-2-2.md`).

## Design decisions

- **Capture and convert are separate steps.** `add` only appends a line to a JSONL file, so capturing stays instant and cannot fail on formatting. All structure is applied later in `convert`.
- **Rule-based conversion in a pure core.** The rules live in `ideavault/core.py` (`render_note()`, `parse_branches()`, `unique_name()`), which does no I/O and is deterministic. `idea.py` only reads and writes files. The same core runs in the browser through Pyodide; the browser tool does not pass branches yet, so it converts every note as a plain note.

## Layout

```
idea.py              CLI: file I/O only
ideavault/core.py    conversion rules (pure)
tests/test_core.py   unit tests for the core
tests/test_idea.py   unit tests for the CLI file handling
```

## Limitations

- Tags must start with `#` and contain only letters, digits, underscores and hyphens. A hyphen may not end a tag: `#ai-tool` is `ai-tool`, `#ai-` is `ai`.
- The inbox is emptied after a successful convert. There is no undo.
- No search or edit command; edit the generated `.md` files directly.

## Tests

```
python -m unittest discover -s tests -v
```
