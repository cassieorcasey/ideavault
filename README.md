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
title: Ide dua
created: 2026-11-30 13:58
tags: [tag3]
---

# Ide dua

- poin a
- poin b #tag3
```

## Run

Python 3.9 or newer.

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

- The first line becomes the title; `#tags` are removed from it.
- Every `#tag` in the text goes into the `tags` frontmatter field.
- The remaining lines are kept as the body, unchanged.
- File names follow `YYYY-MM-DD-HHMM-title-slug.md`. An existing file is never overwritten; a numeric suffix is added instead.

## Design decisions

- **Capture and convert are separate steps.** `add` only appends a line to a JSONL file, so capturing stays instant and cannot fail on formatting. All structure is applied later in `convert`.
- **Rule-based conversion.** The rules are deterministic and testable. `to_markdown()` is a single function, so an LLM step can replace it later without touching the rest.

## Limitations

- Tags must start with `#` and contain only letters, digits and underscores.
- The inbox is emptied after a successful convert. There is no undo.
- No search or edit command; edit the generated `.md` files directly.

## Tests

```
python -m unittest test_idea.py
```
