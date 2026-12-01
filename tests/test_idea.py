import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path
from unittest import mock

import idea
from ideavault.core import DEFAULT_BRANCHES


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


if __name__ == "__main__":
    unittest.main()
