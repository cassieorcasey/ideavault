# AGENTS.md

## Project

ideavault is a small Python CLI that captures ideas into a JSONL inbox and converts them into markdown files with frontmatter.

## Layout

- `idea.py`: all application code
- `test_idea.py`: unit tests (`unittest`)
- `README.md`: usage, conversion rules, design decisions, limitations

## Commands

```
python idea.py add "your idea #tag"   # capture (or pipe text via stdin)
python idea.py list                   # show unconverted ideas
python idea.py convert                # inbox -> markdown files
python -m unittest test_idea.py       # run tests
```

No build step and no dependencies to install.

## Conventions

- Python 3.9 or newer, standard library only.
- CLI messages, docstrings and comments are in Indonesian. The README is in English.
- Keep capture and convert separate: `add` only appends a line to `inbox.jsonl`; formatting happens in `convert`.
- Keep `to_markdown()` deterministic and free of file I/O.
- Never overwrite an existing markdown file.
- When conversion rules change, update the tests and the README.

## Safety

Data defaults to `~/ideas`, which may hold real notes, and `convert` empties the inbox with no undo. When trying the CLI, set `IDEA_DIR` to a temporary folder first.

```
# PowerShell
$env:IDEA_DIR = "$env:TEMP\ideavault-dev"

# bash
export IDEA_DIR="$(mktemp -d)"
```
