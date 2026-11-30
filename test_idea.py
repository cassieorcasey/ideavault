import unittest

from idea import slugify, to_markdown


class ToMarkdownTest(unittest.TestCase):
    def entry(self, text):
        return {"ts": "2026-11-30T13:58", "text": text}

    def test_title_strips_tags(self):
        name, md = to_markdown(self.entry("Tool baru #python #app"))
        self.assertIn("# Tool baru\n", md)
        self.assertIn("tags: [app, python]", md)
        self.assertEqual(name, "2026-11-30-1358-tool-baru.md")

    def test_body_is_kept(self):
        _, md = to_markdown(self.entry("Judul\n- a\n- b #x"))
        self.assertTrue(md.endswith("- a\n- b #x\n"))
        self.assertIn("tags: [x]", md)

    def test_no_tags(self):
        _, md = to_markdown(self.entry("Polos"))
        self.assertIn("tags: []", md)


class SlugTest(unittest.TestCase):
    def test_slug(self):
        self.assertEqual(slugify("Ide  Dua!"), "ide-dua")

    def test_empty_slug(self):
        self.assertEqual(slugify("???"), "ide")


if __name__ == "__main__":
    unittest.main()
