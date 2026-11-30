import unittest

from ideavault.core import render_note, slugify, unique_name

TS = "2026-11-30T13:58"


class RenderNoteTest(unittest.TestCase):
    def test_title_strips_tags(self):
        note = render_note("Tool baru #python #app", TS)
        self.assertIn("# Tool baru\n", note["markdown"])
        self.assertIn("tags: [app, python]", note["markdown"])
        self.assertEqual(note["name"], "2026-11-30-1358-tool-baru.md")
        self.assertEqual(note["title"], "Tool baru")
        self.assertEqual(note["tags"], ["app", "python"])

    def test_body_is_kept(self):
        md = render_note("Judul\n- a\n- b #x", TS)["markdown"]
        self.assertTrue(md.endswith("- a\n- b #x\n"))
        self.assertIn("tags: [x]", md)

    def test_no_tags(self):
        self.assertIn("tags: []", render_note("Polos", TS)["markdown"])

    def test_created_line(self):
        self.assertIn("created: 2026-11-30 13:58\n", render_note("A", TS)["markdown"])

    def test_title_is_quoted(self):
        md = render_note("Fix: bug #x", TS)["markdown"]
        self.assertIn('title: "Fix: bug"\n', md)
        self.assertIn("# Fix: bug\n", md)

    def test_title_with_quote_and_hash_is_escaped(self):
        md = render_note('Dia bilang "halo" a#b', TS)["markdown"]
        self.assertIn('title: "Dia bilang \\"halo\\" a#b"\n', md)

    def test_hyphen_tag_kept(self):
        self.assertEqual(render_note("A #ai-tool #ai", TS)["tags"], ["ai", "ai-tool"])

    def test_trailing_hyphen_not_part_of_tag(self):
        note = render_note("A #ai- b", TS)
        self.assertEqual(note["tags"], ["ai"])

    def test_crlf_input(self):
        md = render_note("Judul\r\n- a\r\n- b", TS)["markdown"]
        self.assertNotIn("\r", md)
        self.assertTrue(md.endswith("# Judul\n\n- a\n- b\n"))

    def test_only_tags_first_line(self):
        note = render_note("#x #y\nisi", TS)
        self.assertEqual(note["title"], "Tanpa judul")
        self.assertEqual(note["tags"], ["x", "y"])


class SlugTest(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(slugify("Ide  Dua!"), "ide-dua")

    def test_empty_slug(self):
        self.assertEqual(slugify("???"), "ide")


class UniqueNameTest(unittest.TestCase):
    def test_free_name_unchanged(self):
        self.assertEqual(unique_name("a.md", set()), "a.md")

    def test_unique_name_keeps_digit_titles(self):
        name = "2026-11-30-1358-ide-2.md"
        self.assertEqual(unique_name(name, {name}), "2026-11-30-1358-ide-2-2.md")

    def test_unique_name_counts_up(self):
        self.assertEqual(unique_name("a.md", {"a.md", "a-2.md"}), "a-3.md")


if __name__ == "__main__":
    unittest.main()
