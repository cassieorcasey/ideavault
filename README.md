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
  md/           converted markdown files
```

## Conversion rules

- The first line becomes the title; `#tags` are removed from it. An empty title becomes `Tanpa judul`.
- The frontmatter title is always quoted (a JSON string, which is valid YAML), so titles with `:`, `"` or `#` stay readable by note apps.
- Every `#tag` in the text goes into the `tags` frontmatter field, sorted and without duplicates.
- The remaining lines are kept as the body, unchanged. Windows line endings (`\r\n`) become `\n`.
- File names follow `YYYY-MM-DD-HHMM-title-slug.md`. An existing file is never overwritten; `-2`, `-3`, … is appended to the whole name instead (`ide-2.md` becomes `ide-2-2.md`).

## Design decisions

- **Capture and convert are separate steps.** `add` only appends a line to a JSONL file, so capturing stays instant and cannot fail on formatting. All structure is applied later in `convert`.
- **Rule-based conversion in a pure core.** The rules live in `ideavault/core.py` (`render_note()`, `unique_name()`), which does no I/O and is deterministic. `idea.py` only reads and writes files. The same core runs in the browser through Pyodide.

## Layout

```
idea.py              CLI: file I/O only
ideavault/core.py    conversion rules (pure)
tests/test_core.py   unit tests
```

## Limitations

- Tags must start with `#` and contain only letters, digits, underscores and hyphens. A hyphen may not end a tag: `#ai-tool` is `ai-tool`, `#ai-` is `ai`.
- The inbox is emptied after a successful convert. There is no undo.
- No search or edit command; edit the generated `.md` files directly.

## Tests

```
python -m unittest discover -s tests -v
```
