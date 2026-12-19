# ideavault

A small Python CLI that captures ideas as one-line notes and converts them into markdown files with frontmatter. Standard library only.

## Voice Capture · Neuron 1.5

Open [IdeaVault](https://cassieorcasey.github.io/cassandra-shell/tools/?open=ideavault). In the new idea editor, select **ID** or **EN** to change the dictation language and access voice settings. Indonesian is the default. The browser remembers the language when local storage is available.

- Press the microphone or **Alt+Shift+V**. Review the privacy notice and press **Mulai** on first use. Allow microphone access when prompted.
- Speak, then press the microphone or the shortcut again to finish. **Esc** cancels the current dictation and keeps typed text. Interim words appear only in the preview.
- Final text goes into the current draft at the caret (after a selection). Review it before saving to the inbox. If it would exceed 5,000 characters, copy the full transcript from the recovery field before closing it.

### Voice-to-Structure (Phase 4)

Choose **Struktur** in the dictation settings. Speak one command, followed by its content, per recording. Review or edit the resulting transcript and select **Terapkan** to append the structured line to the draft. Select **Sisipkan teks** to insert it as ordinary text instead. Commands are never interpreted in ordinary dictation mode.

| Indonesian | English | Result |
| --- | --- | --- |
| `judul Project` | `title Project` | `Project` (empty draft only) |
| `cabang Research` | `branch Research` | `## Research` |
| `poin Prototype` | `point Prototype` | `- Prototype` |
| `subpoin Samples` | `subpoint Samples` | `  - Samples` |

A title must precede branches, a branch must precede points, and a top-level point must precede subpoints. The editor preserves existing text, refuses to add structure inside open code fences, and enforces the same 5,000-character draft limit.

### Local Whisper (Phase 5, experimental)

Choose **Whisper lokal** instead of **Peramban** for on-device transcription with [Whisper Tiny](https://huggingface.co/Xenova/whisper-tiny) through Transformers.js and WebAssembly. The first run downloads the runtime and quantized multilingual model (model weights alone are about 41 MB); the browser may cache them. A network connection may still be needed later for uncached assets. This is local inference, not a guaranteed offline application. Record up to 30 seconds, then wait for transcription; unlike browser recognition, local mode has no live transcript. Cancel to release the microphone and terminate the worker. No audio is uploaded, persisted, or automatically sent to another recognition service on failure.

Voice Capture is a [web feature](https://github.com/cassieorcasey/cassandra-shell/tree/main/src/tools). It requires HTTPS and a compatible browser. Browser speech recognition may send audio to its provider and require a network connection. Performance and Indonesian recognition accuracy in local mode vary by device and still need real-device validation. IdeaVault does not store audio. Draft text is saved locally. Typing, the Python CLI and Markdown conversion work independently of dictation.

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
python idea.py list --md              # show converted notes, newest first
python idea.py edit 2                 # edit idea 2 in the inbox
python idea.py edit 2026-11-30-rapat  # edit a note by (part of) its file name
```

`edit` opens the text in your editor: `VISUAL`, then `EDITOR`, otherwise Notepad on Windows and `nano` elsewhere.

- A number edits that idea in the inbox, as numbered by `list`. Anything else picks a note in `md/`: the exact file name, with or without `.md`, or a part of it that matches one note only. A year alone such as `2026` is a number, so use a part with a hyphen (`2026-11-30`).
- A note is edited through its original text (the `source` frontmatter field) and rendered again. Its file name and `created` time stay the same, even when the title changes.
- Nothing is written when the editor fails or the text is empty or unchanged.
- If the editor closes within a second without changes, `edit` stops with a message. Windows 11 Notepad does this when it opens the file as a tab in a window that is already open: close that window first, or set `EDITOR` to an editor that waits.
- If the note file was changed by hand, or was made with the old branch codes, `edit` asks before replacing it. A file saved with Windows line endings does not count as changed.

Data lives in `~/ideas` by default. Set `IDEA_DIR` to use another folder.

```
$IDEA_DIR/
  inbox.jsonl   raw captures, one idea per line
  md/           converted markdown files
```

## Mind map notes

Name the branches with `## Name` lines and the note becomes a tree:

```
Rencana blog
## Masalah
pembaca sepi
## Solusi
tulis rutin
  tiap Senin
## Pertanyaan
topik apa dulu
```

`convert` turns it into this body (after the frontmatter):

```markdown
# Rencana blog

## Masalah

- pembaca sepi

## Solusi

- tulis rutin
  - tiap Senin

## Pertanyaan

- topik apa dulu
```

Rules:

- A marker is an unindented line (less than 2 spaces) of exactly `##`, a space and a name. `###`, `#tag`, an indented `  ## Name` and `##` without a name are ordinary text.
- Every line after `## Name` belongs to that branch until the next marker. Lines before the first marker go to a final `Lain-lain` section.
- A line indented by 2 or more spaces (a tab counts as 2) is a child of the nearest line above that is indented less.
- Blank lines are ignored, and a leading `-`, `*` or `+` list marker is dropped. A line that is only a marker adds no item; the indented lines below it move up one level.
- Markers whose names differ only in case are merged; a marker with no lines below it adds no section.
- A line that starts with ```` ``` ```` or `~~~` opens or closes a code fence. Inside a fence, `## Name` is ordinary text, not a marker. An unclosed fence runs to the end of the note.
- Empty branches remain visible as nodes without children, even when every branch is empty. A note with no marker stays a plain note.

Older versions used branch codes (`t:`, `l:`, `?:`) and a `cabang.txt` file. Both are gone: `t: x` is now ordinary text and `cabang.txt` is ignored. Notes already converted keep their files. When you `edit` one that used codes, rewrite the codes as `## Name` lines; `edit` asks before replacing the file, because the old sections would otherwise turn into plain text.

## Conversion rules

- The first line becomes the title; `#tags` are removed from it. An empty title becomes `Tanpa judul`.
- The frontmatter title is always quoted (a JSON string, which is valid YAML), so titles with `:`, `"` or `#` stay readable by note apps.
- Every `#tag` in the text goes into the `tags` frontmatter field, sorted and without duplicates.
- The original text is kept in the `source` frontmatter field as a one-line JSON string (line endings become `\n`; the Unicode line separators U+0085, U+2028 and U+2029 are escaped). Rendering `source` again with the same `created` time gives the same file.
- In a plain note (see Mind map notes) the remaining lines are kept as the body, unchanged. Windows line endings (`\r\n`) become `\n`.
- File names follow `YYYY-MM-DD-HHMM-title-slug.md`. An existing file is never overwritten; `-2`, `-3`, … is appended to the whole name instead (`ide-2.md` becomes `ide-2-2.md`).

## Importing markdown

The web tool in cassandra-suite can upload `.md` files (several files or a whole folder) into its vault. The rules live in `import_markdown(markdown, filename, modified, max_source=5000)` in `ideavault/core.py`; there is no CLI `import` command.

- A file whose name does not end in `.md` (any case) is skipped with the reason `bukan .md`.
- A file already in IdeaVault format (frontmatter with `created` and a readable `source`) is kept as is; only a leading BOM is dropped and line endings become `\n`.
- Any other file is converted: a leading BOM is dropped, line endings become `\n`, and a foreign frontmatter is removed. A leading `---` counts as frontmatter only when a closing `---` follows and at least one `key: value` line sits between them; otherwise it is ordinary content.
- If the first non-blank line is `# Title` (one `#`), the `# ` is dropped and that line becomes the title. Otherwise a frontmatter `title:` (quotes removed) is put in front as the title line. A first line of `## Name` is kept, so nothing is lost.
- Blank lines at both ends are dropped. The rest is stored as `source` and rendered with `render_note`, so the note can be edited and becomes a mind map when it has `## Name` branches outside code fences.
- `created` comes from a file name that starts with `YYYY-MM-DD-HHMM-` and is a real date and time; otherwise it is `modified`, the file's last-modified time given by the caller.
- The note name is always the name `render_note` gives. A file downloaded from the web tool and uploaded again therefore gets its old name, and the web tool reports it as a duplicate instead of overwriting.
- Empty files (or files that are only frontmatter) are skipped as `kosong`; a `source` longer than `max_source` characters is skipped as `terlalu panjang (N > M karakter)`.
- Frontmatter `tags:` from other apps are ignored; tags come only from `#tag` in the text.

## Design decisions

- **Capture and convert are separate steps.** `add` only appends a line to a JSONL file, so capturing stays instant and cannot fail on formatting. All structure is applied later in `convert`.
- **Rule-based conversion in a pure core.** The rules live in `ideavault/core.py` (`render_note()`, `read_meta()`, `parse_branches()`, `unique_name()`), which does no I/O and is deterministic. `idea.py` only reads and writes files. The same core runs in the browser through Pyodide, so the CLI and the web tool render notes the same way.
- **Branches live in the text, not in a settings file.** `## Name` reads like the markdown it produces, needs nothing to remember or configure, and keeps each note self-contained: rendering depends only on `source`, so the CLI and the web tool always agree and `edit` never changes a note because a setting changed. This replaced the earlier branch codes and `cabang.txt`.
- **`edit` is the only command that overwrites a note.** It writes to a temporary file in the same folder and then replaces the note, so a crash leaves the old file intact. `convert` never overwrites.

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
- No search command.
- No CLI `import` command; uploading `.md` files is done in the web tool. Tags in a foreign frontmatter are ignored on upload.
- Notes converted before the `source` field existed cannot be edited with `edit`; edit those `.md` files directly.
- Notes copied or downloaded from the web tool contain only the body, without frontmatter, so `edit` cannot open them. Edit them in the web tool instead.
- Edits made by hand in a `.md` file are lost if you later run `edit` on it and confirm the overwrite.

## Tests

```
python -m unittest discover -s tests -v
```
