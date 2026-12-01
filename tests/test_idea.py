import contextlib
import io
import json
import os
import stat
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import idea
from ideavault.core import DEFAULT_BRANCHES, render_note

TS = "2026-11-30T13:58"


class TempDirTest(unittest.TestCase):
    """Folder data sementara; ~/ideas tidak pernah disentuh."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        patch = mock.patch.multiple(
            idea, ROOT=self.root, INBOX=self.root / "inbox.jsonl", OUT=self.root / "md"
        )
        patch.start()
        self.addCleanup(patch.stop)

    def write_branches(self, content, encoding="utf-8"):
        (self.root / "cabang.txt").write_text(content, encoding=encoding)


class LoadBranchesTest(TempDirTest):
    def test_missing_file_uses_defaults(self):
        self.assertEqual(idea.load_branches(self.root), (list(DEFAULT_BRANCHES), []))

    def test_file_is_used_and_bom_is_accepted(self):
        self.write_branches("b: Biaya\n", encoding="utf-8-sig")
        self.assertEqual(idea.load_branches(self.root), ([("b", "Biaya")], []))

    def test_empty_file_aborts(self):
        for content in ("", "  \n\n"):
            with self.subTest(content=content):
                self.write_branches(content)
                with self.assertRaisesRegex(idea.BranchFileError, "kosong"):
                    idea.load_branches(self.root)

    def test_all_lines_broken_aborts_with_every_reason(self):
        self.write_branches("rusak\nx:\n")
        with self.assertRaises(idea.BranchFileError) as caught:
            idea.load_branches(self.root)
        self.assertIn("baris 1", str(caught.exception))
        self.assertIn("baris 2", str(caught.exception))

    def test_partly_broken_keeps_valid_lines(self):
        self.write_branches("rusak\nt: Tujuan\nt: Lagi\n")
        branches, warnings = idea.load_branches(self.root)
        self.assertEqual(branches, [("t", "Tujuan")])
        self.assertEqual(len(warnings), 2)

    def test_not_utf8_aborts(self):
        (self.root / "cabang.txt").write_bytes(b"t: \xff\n")
        with self.assertRaises(idea.BranchFileError):
            idea.load_branches(self.root)

    def test_directory_instead_of_file_aborts(self):
        (self.root / "cabang.txt").mkdir()
        with self.assertRaises(idea.BranchFileError):
            idea.load_branches(self.root)


class ConvertTest(TempDirTest):
    def write_inbox(self, text):
        entry = {"ts": "2026-11-30T13:58", "text": text}
        idea.INBOX.write_text(json.dumps(entry) + "\n", encoding="utf-8")

    def run_convert(self):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
            idea.convert()
        return out.getvalue(), err.getvalue()

    def only_note(self):
        (path,) = idea.OUT.glob("*.md")
        return path.read_text(encoding="utf-8")

    def test_default_branches_build_a_mind_map(self):
        self.write_inbox("Ide\nt: x")
        self.run_convert()
        self.assertIn("## Tujuan\n\n- x\n", self.only_note())

    def test_custom_branches_are_used(self):
        self.write_branches("b: Biaya\n")
        self.write_inbox("Ide\nb: murah")
        self.run_convert()
        self.assertIn("## Biaya\n\n- murah\n", self.only_note())

    def test_abort_keeps_inbox_and_creates_nothing(self):
        self.write_branches("")
        self.write_inbox("Ide\nt: x")
        before = idea.INBOX.read_bytes()
        with self.assertRaises(SystemExit) as caught:
            self.run_convert()
        self.assertIn("cabang.txt", str(caught.exception.code))
        self.assertEqual(idea.INBOX.read_bytes(), before)
        self.assertFalse(idea.OUT.exists())

    def test_warnings_go_to_stderr(self):
        self.write_branches("rusak\nt: Tujuan\n")
        self.write_inbox("Ide\nt: x")
        out, err = self.run_convert()
        self.assertIn("cabang.txt baris 1", err)
        self.assertNotIn("cabang.txt", out)
        self.assertEqual(idea.INBOX.read_text(encoding="utf-8"), "")

    def test_empty_inbox_ignores_broken_branch_file(self):
        self.write_branches("")
        out, _ = self.run_convert()
        self.assertIn("Inbox kosong.", out)

    def test_add_and_list_never_read_branch_file(self):
        self.write_branches("")
        with contextlib.redirect_stdout(io.StringIO()):
            idea.add("Ide\nt: x")
            idea.list_inbox()
        self.assertEqual(len(idea.load()), 1)



def quiet():
    """Tampung stdout dan stderr."""
    out, err = io.StringIO(), io.StringIO()
    stack = contextlib.ExitStack()
    stack.enter_context(contextlib.redirect_stdout(out))
    stack.enter_context(contextlib.redirect_stderr(err))
    return stack, out, err


class AtomicWriteTest(TempDirTest):
    def test_atomic_write_replaces_content(self):
        path = self.root / "a.md"
        path.write_text("lama", encoding="utf-8")
        idea.atomic_write(path, "baru\nbaris ✓\n")
        self.assertEqual(path.read_bytes(), "baru\nbaris ✓\n".encode("utf-8"))
        self.assertEqual(sorted(os.listdir(self.root)), ["a.md"])

    def test_atomic_write_failure_keeps_old_file_and_removes_temp(self):
        path = self.root / "a.md"
        path.write_text("lama", encoding="utf-8")
        with mock.patch.object(idea.os, "replace", side_effect=OSError("mati")):
            with self.assertRaises(OSError):
                idea.atomic_write(path, "baru")
        self.assertEqual(path.read_text(encoding="utf-8"), "lama")
        self.assertEqual(sorted(os.listdir(self.root)), ["a.md"])

    def test_atomic_write_copies_mode_of_existing_file(self):
        path = self.root / "a.md"
        path.write_text("lama", encoding="utf-8")
        mode = stat.S_IMODE(path.stat().st_mode)
        with mock.patch.object(idea.os, "chmod", wraps=os.chmod) as chmod:
            idea.atomic_write(path, "baru")
        self.assertEqual(chmod.call_count, 1)
        self.assertEqual(chmod.call_args.args[1], mode)

    @unittest.skipUnless(os.name == "posix", "hak akses POSIX")
    def test_atomic_write_keeps_permissions_on_posix(self):
        path = self.root / "a.md"
        path.write_text("lama", encoding="utf-8")
        os.chmod(path, 0o644)
        idea.atomic_write(path, "baru")
        self.assertEqual(stat.S_IMODE(path.stat().st_mode), 0o644)


class EditorCommandTest(unittest.TestCase):
    def test_visual_beats_editor(self):
        self.assertEqual(idea.editor_command({"VISUAL": "code -w", "EDITOR": "vim"}, "posix"), ["code", "-w"])
        self.assertEqual(idea.editor_command({"EDITOR": "vim -n"}, "posix"), ["vim", "-n"])

    def test_blank_values_ignored(self):
        self.assertEqual(idea.editor_command({"VISUAL": "  ", "EDITOR": "vim"}, "posix"), ["vim"])
        self.assertEqual(idea.editor_command({"VISUAL": "", "EDITOR": " "}, "posix"), ["nano"])

    def test_windows_falls_back_to_notepad(self):
        self.assertEqual(idea.editor_command({}, "nt"), ["notepad"])

    def test_posix_falls_back_to_nano(self):
        self.assertEqual(idea.editor_command({}, "posix"), ["nano"])

    def test_windows_quoted_path_keeps_backslashes_without_quotes(self):
        env = {"EDITOR": '"C:\\Program Files\\Notepad++\\notepad++.exe" -multiInst'}
        self.assertEqual(
            idea.editor_command(env, "nt"),
            ["C:\\Program Files\\Notepad++\\notepad++.exe", "-multiInst"],
        )


class RunEditorTest(unittest.TestCase):
    def setUp(self):
        patch = mock.patch.dict(os.environ, {"VISUAL": "fake-editor --wait"})
        patch.start()
        self.addCleanup(patch.stop)
        self.seen = []

    def fake_run(self, write=None, code=0, error=None):
        def run(cmd, *args, **kwargs):
            self.seen.append(cmd)
            path = Path(cmd[-1])
            self.seen_text = path.read_text(encoding="utf-8")
            if error:
                raise error
            if write is not None:
                path.write_text(write, encoding="utf-8")
            return subprocess.CompletedProcess(cmd, code)

        return mock.patch.object(idea.subprocess, "run", side_effect=run)

    def test_run_editor_returns_edited_text(self):
        with self.fake_run(write="baru\n"):
            self.assertEqual(idea.run_editor("lama"), "baru\n")
        self.assertEqual(self.seen[0][:2], ["fake-editor", "--wait"])
        self.assertTrue(self.seen[0][-1].endswith(".txt"))
        self.assertEqual(self.seen_text, "lama")

    def quick(self):
        """Editor selesai 0,3 detik setelah dibuka."""
        return mock.patch.object(idea.time, "monotonic", side_effect=[100.0, 100.3])

    def test_run_editor_quick_exit_without_change_raises(self):
        # Notepad Windows 11 bisa membuka berkas sebagai tab di jendela lain lalu langsung keluar
        with self.fake_run(), self.quick():
            with self.assertRaisesRegex(RuntimeError, "tab"):
                idea.run_editor("lama")
        self.assertFalse(Path(self.seen[0][-1]).exists())

    def test_run_editor_quick_exit_with_change_is_fine(self):
        with self.fake_run(write="baru"), self.quick():
            self.assertEqual(idea.run_editor("lama"), "baru")

    def test_run_editor_slow_exit_without_change_is_fine(self):
        with self.fake_run(), mock.patch.object(idea.time, "monotonic", side_effect=[100.0, 105.0]):
            self.assertEqual(idea.run_editor("lama"), "lama")

    def test_run_editor_drops_bom(self):
        with self.fake_run(write="\ufeffbaru"):
            self.assertEqual(idea.run_editor("lama"), "baru")

    def test_run_editor_nonzero_exit_raises(self):
        with self.fake_run(write="baru", code=1):
            with self.assertRaisesRegex(RuntimeError, "VISUAL"):
                idea.run_editor("lama")

    def test_run_editor_missing_editor_raises(self):
        with self.fake_run(error=FileNotFoundError("tidak ada")):
            with self.assertRaisesRegex(RuntimeError, "EDITOR"):
                idea.run_editor("lama")

    def test_run_editor_removes_temp_file(self):
        for kwargs in ({"write": "baru"}, {"code": 2}, {"error": FileNotFoundError()}):
            with self.subTest(case=sorted(kwargs)):
                self.seen.clear()
                with self.fake_run(**kwargs):
                    try:
                        idea.run_editor("lama")
                    except RuntimeError:
                        pass
                self.assertFalse(Path(self.seen[0][-1]).exists())


class NoteFilesTest(TempDirTest):
    def write_note(self, text, branches=DEFAULT_BRANCHES, name=None, ts=TS):
        note = render_note(text, ts, branches)
        idea.OUT.mkdir(parents=True, exist_ok=True)
        path = idea.OUT / (name or note["name"])
        path.write_bytes(note["markdown"].encode("utf-8"))
        return path


class ResolveNoteTest(NoteFilesTest):
    def setUp(self):
        super().setUp()
        self.a = self.write_note("Rapat tim", name="2026-11-30-1358-rapat-tim.md")
        self.b = self.write_note("Rapat klien", name="2026-12-01-0900-rapat-klien.md")
        self.c = self.write_note("Rapat", name="2026-12-01-0900-rapat.md")

    def test_resolve_exact_name_with_and_without_extension(self):
        self.assertEqual(idea.resolve_note("2026-12-01-0900-rapat.md"), self.c)
        self.assertEqual(idea.resolve_note("2026-12-01-0900-rapat"), self.c)

    def test_resolve_unique_fragment_case_insensitive(self):
        self.assertEqual(idea.resolve_note("KLIEN"), self.b)
        self.assertEqual(idea.resolve_note("2026-11-30"), self.a)

    def test_resolve_ambiguous_lists_candidates(self):
        with self.assertRaises(LookupError) as caught:
            idea.resolve_note("rapat")
        for path in (self.a, self.b, self.c):
            self.assertIn(path.name, str(caught.exception))

    def test_resolve_no_match_raises(self):
        with self.assertRaisesRegex(LookupError, "belanja"):
            idea.resolve_note("belanja")

    def test_resolve_ignores_other_files(self):
        (idea.OUT / "catatan-tim.txt").write_text("x", encoding="utf-8")
        self.assertEqual(idea.resolve_note("tim"), self.a)


class ResolveWithoutFolderTest(TempDirTest):
    def test_resolve_without_md_folder_raises(self):
        with self.assertRaisesRegex(LookupError, "Belum ada catatan"):
            idea.resolve_note("apa saja")


class EditInboxTest(TempDirTest):
    def setUp(self):
        super().setUp()
        entries = [{"ts": "2026-11-30T13:58", "text": "Satu"}, {"ts": "2026-11-30T14:00", "text": "Dua ✓\nisi"}]
        idea.INBOX.write_text("".join(json.dumps(e, ensure_ascii=False) + "\n" for e in entries), encoding="utf-8")
        self.before = idea.INBOX.read_bytes()

    def test_edit_inbox_replaces_text_keeps_ts_and_other_entries(self):
        self.assertTrue(idea.edit_inbox(2, lambda old: "  Dua baru\r\nisi\r\n"))
        self.assertEqual(
            idea.load(),
            [{"ts": "2026-11-30T13:58", "text": "Satu"}, {"ts": "2026-11-30T14:00", "text": "Dua baru\nisi"}],
        )

    def test_edit_inbox_passes_current_text(self):
        seen = []
        idea.edit_inbox(2, lambda old: seen.append(old) or old)
        self.assertEqual(seen, ["Dua ✓\nisi"])

    def test_edit_inbox_trailing_newline_only_is_unchanged(self):
        self.assertFalse(idea.edit_inbox(2, lambda old: old.replace("\n", "\r\n") + "\r\n"))
        self.assertEqual(idea.INBOX.read_bytes(), self.before)

    def test_edit_inbox_empty_text_cancels(self):
        self.assertFalse(idea.edit_inbox(1, lambda old: " \n\n"))
        self.assertEqual(idea.INBOX.read_bytes(), self.before)

    def test_edit_inbox_bad_number_message_hints_note_fragments(self):
        for number in (0, 3, 99, 2026):
            with self.subTest(number=number):
                with self.assertRaises(LookupError) as caught:
                    idea.edit_inbox(number, lambda old: self.fail("editor tidak boleh dibuka"))
                self.assertIn("2026-11-30", str(caught.exception))
        self.assertEqual(idea.INBOX.read_bytes(), self.before)


class EditNoteTest(NoteFilesTest):
    TEXT = "Aplikasi kebiasaan\nt: konsisten 30 hari\nl: tentukan 3 kebiasaan"

    def setUp(self):
        super().setUp()
        self.path = self.write_note(self.TEXT)
        self.before = self.path.read_bytes()

    def edit_note(self, new_text, confirm=None):
        confirm = confirm or (lambda message: self.fail("tidak boleh bertanya"))
        stack, _, self.err = quiet()
        with stack:
            return idea.edit_note("kebiasaan", lambda old: new_text, confirm)

    def test_edit_note_passes_source_to_editor(self):
        seen = []
        idea.edit_note("kebiasaan", lambda old: seen.append(old) or old, lambda m: True)
        self.assertEqual(seen, [self.TEXT])

    def test_edit_note_rerenders_with_original_created(self):
        new = self.TEXT + "\n?: kapan mulai?"
        self.assertTrue(self.edit_note(new))
        self.assertEqual(self.path.read_text(encoding="utf-8"), render_note(new, TS, DEFAULT_BRANCHES)["markdown"])
        self.assertIn("created: 2026-11-30 13:58\n", self.path.read_text(encoding="utf-8"))

    def test_edit_note_keeps_file_name_when_title_changes(self):
        self.assertTrue(self.edit_note("Judul lain sama sekali\nt: x"))
        self.assertEqual(sorted(p.name for p in idea.OUT.iterdir()), [self.path.name])
        self.assertIn("# Judul lain sama sekali\n", self.path.read_text(encoding="utf-8"))

    def test_edit_note_rebuilds_mind_map_sections(self):
        self.write_branches("b: Biaya\nt: Tujuan\n")
        self.assertTrue(self.edit_note("Aplikasi kebiasaan\nb: gratis\nt: konsisten", confirm=lambda m: True))
        body = self.path.read_text(encoding="utf-8").split("---\n\n", 1)[1]
        self.assertEqual(body, "# Aplikasi kebiasaan\n\n## Biaya\n\n- gratis\n\n## Tujuan\n\n- konsisten\n")

    def test_edit_heading_note_ignores_cabang_txt_change(self):
        text = "Rencana kebiasaan\n## Masalah\nlupa\n## Solusi\npengingat"
        self.path.write_text(render_note(text, TS, DEFAULT_BRANCHES)["markdown"], encoding="utf-8", newline="\n")
        self.write_branches("x: Lain\n")
        self.assertTrue(self.edit_note(text + "\n  tiap pagi"))  # tidak bertanya "diubah manual"
        body = self.path.read_text(encoding="utf-8").split("---\n\n", 1)[1]
        self.assertEqual(body, "# Rencana kebiasaan\n\n## Masalah\n\n- lupa\n\n## Solusi\n\n- pengingat\n  - tiap pagi\n")

    def test_edit_note_without_source_raises_valueerror(self):
        old = self.write_note("Lama", name="2026-01-01-0000-lama.md")
        old.write_text('---\ntitle: "Lama"\ncreated: 2026-01-01 00:00\ntags: []\n---\n\n# Lama\n', encoding="utf-8")
        before = old.read_bytes()
        with self.assertRaisesRegex(ValueError, "langsung di berkas"):
            idea.edit_note("lama", lambda old: self.fail("editor tidak boleh dibuka"), lambda m: True)
        self.assertEqual(old.read_bytes(), before)

    def test_edit_note_unchanged_text_does_not_write_or_confirm(self):
        self.path.write_bytes(self.before + b"diubah manual\n")
        before = self.path.read_bytes()
        self.assertFalse(self.edit_note(self.TEXT.replace("\n", "\r\n") + "\r\n\r\n"))
        self.assertFalse(self.edit_note("   "))
        self.assertEqual(self.path.read_bytes(), before)

    def test_edit_note_manual_changes_ask_confirmation(self):
        self.path.write_bytes(self.before + b"\ntambahan manual\n")
        asked = []
        self.assertTrue(self.edit_note(self.TEXT + "\nl: baru", confirm=lambda m: asked.append(m) or True))
        self.assertEqual(len(asked), 1)
        self.assertIn(self.path.name, asked[0])
        self.assertNotIn("tambahan manual", self.path.read_text(encoding="utf-8"))

    def test_edit_note_declined_confirmation_leaves_file(self):
        self.path.write_bytes(self.before + b"\ntambahan manual\n")
        before = self.path.read_bytes()
        self.assertFalse(self.edit_note(self.TEXT + "\nl: baru", confirm=lambda m: False))
        self.assertEqual(self.path.read_bytes(), before)

    def test_edit_note_changed_branches_ask_confirmation(self):
        self.write_branches("t: Target\n")
        asked = []
        self.assertTrue(self.edit_note(self.TEXT + "\nt: lagi", confirm=lambda m: asked.append(m) or True))
        self.assertEqual(len(asked), 1)

    def test_edit_note_crlf_file_is_not_flagged_as_manual_change(self):
        self.path.write_bytes(self.before.replace(b"\n", b"\r\n"))
        self.assertTrue(self.edit_note(self.TEXT + "\n?: kapan?"))
        self.assertNotIn(b"\r", self.path.read_bytes())

    def test_edit_note_bom_file_is_not_flagged_as_manual_change(self):
        self.path.write_bytes(b"\xef\xbb\xbf" + self.before)
        self.assertTrue(self.edit_note(self.TEXT + "\n?: kapan?"))

    def test_edit_note_broken_cabang_aborts_before_editor(self):
        self.write_branches("rusak\n")
        with self.assertRaises(idea.BranchFileError):
            idea.edit_note("kebiasaan", lambda old: self.fail("editor tidak boleh dibuka"), lambda m: True)
        self.assertEqual(self.path.read_bytes(), self.before)

    def test_edit_note_branch_warnings_go_to_stderr(self):
        self.write_branches("t: Tujuan\nl: Langkah\nrusak\n")
        self.edit_note(self.TEXT + "\nl: lagi")
        self.assertIn("cabang.txt baris 3", self.err.getvalue())


class ListNotesTest(NoteFilesTest):
    def test_list_notes_newest_first(self):
        for name in ("2026-11-30-1358-a.md", "2026-12-01-0900-b.md", "2026-11-30-1400-c.md"):
            self.write_note("x", name=name)
        (idea.OUT / "bukan-catatan.txt").write_text("x", encoding="utf-8")
        stack, out, _ = quiet()
        with stack:
            idea.list_notes()
        self.assertEqual(
            out.getvalue().splitlines(),
            ["2026-12-01-0900-b.md", "2026-11-30-1400-c.md", "2026-11-30-1358-a.md"],
        )

    def test_list_notes_empty(self):
        stack, out, _ = quiet()
        with stack:
            idea.list_notes()
        self.assertEqual(out.getvalue(), "Belum ada catatan.\n")


class MainEditTest(NoteFilesTest):
    def run_main(self, *argv, edited=None, answer="n"):
        stack, out, err = quiet()
        editor = mock.patch.object(idea, "run_editor", side_effect=lambda old: old if edited is None else edited)
        with stack, mock.patch.object(idea.sys, "argv", ["idea.py", *argv]), editor, mock.patch(
            "builtins.input", return_value=answer
        ):
            try:
                idea.main()
                code = 0
            except SystemExit as stop:
                code = stop.code
        return code, out.getvalue(), err.getvalue()

    def test_edit_year_is_rejected_with_hint(self):
        code, _, _ = self.run_main("edit", "2026")
        self.assertIn("2026-11-30", str(code))

    def test_edit_inbox_number(self):
        idea.INBOX.write_text(json.dumps({"ts": TS, "text": "Satu"}) + "\n", encoding="utf-8")
        self.assertEqual(self.run_main("edit", "1", edited="Satu baru")[:2], (0, "Ide 1 diubah.\n"))
        self.assertEqual(self.run_main("edit", "1")[:2], (0, "Tidak ada perubahan.\n"))

    def test_edit_note_and_confirmation_answers(self):
        path = self.write_note("Ide\nt: x")
        updated = f"Catatan {path.name} diperbarui.\n"
        self.assertEqual(self.run_main("edit", "ide", edited="Ide\nt: y")[:2], (0, updated))
        path.write_text(path.read_text(encoding="utf-8") + "manual\n", encoding="utf-8")
        self.assertEqual(self.run_main("edit", "ide", edited="Ide\nt: z", answer="")[:2], (0, "Tidak ada perubahan.\n"))
        self.assertEqual(self.run_main("edit", "ide", edited="Ide\nt: z", answer="Ya")[:2], (0, updated))

    def test_edit_errors_exit_with_message(self):
        code, _, _ = self.run_main("edit", "tidak-ada")
        self.assertIn("Belum ada catatan", str(code))
        self.write_note("Lama", name="2026-01-01-0000-lama.md").write_text("# Lama\n", encoding="utf-8")
        code, _, _ = self.run_main("edit", "lama")
        self.assertIn("langsung di berkas", str(code))
        self.write_branches("rusak\n")
        code, _, _ = self.run_main("edit", "lama")
        self.assertIn("cabang.txt", str(code))

    def test_list_md(self):
        self.write_note("x", name="2026-11-30-1358-a.md")
        self.assertEqual(self.run_main("list", "--md")[:2], (0, "2026-11-30-1358-a.md\n"))


if __name__ == "__main__":
    unittest.main()
