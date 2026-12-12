import unittest

from ideavault.core import (
    import_markdown,
    parse_branches,
    read_meta,
    render_note,
    slugify,
    unique_name,
)

TS = "2026-11-30T13:58"


def node(text, *children):
    return {"text": text, "children": list(children)}


def sections(text):
    """{nama bagian: simpul} dari tree, untuk perbandingan ringkas."""
    return {s["name"]: s["nodes"] for s in parse_branches(text)["sections"]}


def body(text):
    """Markdown setelah frontmatter."""
    return render_note(text, TS)["markdown"].split("---\n\n", 1)[1]


class HeadingBranchesTest(unittest.TestCase):
    EXAMPLE = (
        "Rencana blog\n"
        "## Masalah\n"
        "pembaca sepi\n"
        "## Solusi\n"
        "tulis rutin\n"
        "  tiap Senin\n"
        "## Pertanyaan\n"
        "topik apa dulu"
    )

    def test_markdown_exact(self):
        self.assertEqual(
            body(self.EXAMPLE),
            "# Rencana blog\n\n"
            "## Masalah\n\n- pembaca sepi\n\n"
            "## Solusi\n\n- tulis rutin\n  - tiap Senin\n\n"
            "## Pertanyaan\n\n- topik apa dulu\n",
        )

    def test_exact_tree(self):
        self.assertEqual(
            parse_branches("Ide #x\n## A\na\n  b"),
            {"idea": "Ide", "mindmap": True, "sections": [{"name": "A", "nodes": [node("a", node("b"))]}]},
        )

    def test_lines_before_first_heading_go_to_other(self):
        self.assertEqual(
            sections("Ide\nawal\n  anak\n## A\nx"),
            {"A": [node("x")], "Lain-lain": [node("awal", node("anak"))]},
        )

    def test_former_codes_are_plain_text(self):
        self.assertEqual(
            sections("Ide\nt: tujuan\n## A\nl: langkah\n  ?: tanya"),
            {"A": [node("l: langkah", node("?: tanya"))], "Lain-lain": [node("t: tujuan")]},
        )

    def test_list_markers_are_dropped(self):
        self.assertEqual(
            sections("Ide\n## A\n- satu\n  * dua\n  + tiga\n-5 derajat"),
            {"A": [node("satu", node("dua"), node("tiga")), node("-5 derajat")]},
        )

    def test_not_markers(self):
        for line in ("### A", "#tag", "##", "##   ", "  ## A", "\t## A", "##A"):
            with self.subTest(line=line):
                self.assertFalse(parse_branches(f"Ide\n{line}\nx")["mindmap"])

    def test_single_space_indent_still_marks(self):
        self.assertEqual(sections("Ide\n ## A\nx"), {"A": [node("x")]})

    def test_name_is_stripped(self):
        self.assertEqual(sections("Ide\n##   A b  \nx"), {"A b": [node("x")]})

    def test_duplicate_names_merge_case_insensitively(self):
        text = "Ide\n## A\nx\n## B\ny\n## a\nz"
        self.assertEqual(sections(text), {"A": [node("x"), node("z")], "B": [node("y")]})
        self.assertEqual([s["name"] for s in parse_branches(text)["sections"]], ["A", "B"])

    def test_empty_heading_is_rendered(self):
        self.assertEqual(sections("Ide\n## Kosong\n## A\nx"), {"Kosong": [], "A": [node("x")]})
        self.assertEqual(body("Ide\n## Kosong\n## A\nx"), "# Ide\n\n## Kosong\n\n## A\n\n- x\n")

    def test_other_comes_last(self):
        self.assertEqual([s["name"] for s in parse_branches("Ide\nawal\n## A\nx")["sections"]], ["A", "Lain-lain"])

    def test_heading_named_other_merges_with_other(self):
        self.assertEqual(sections("Ide\nawal\n## Lain-lain\nx"), {"Lain-lain": [node("awal"), node("x")]})

    def test_tags_stay_in_text_and_go_to_frontmatter(self):
        note = render_note("Ide #a\n## A #riset\nx #b\n#c", TS)
        self.assertEqual(note["tags"], ["a", "b", "c", "riset"])
        self.assertIn("## A #riset\n\n- x #b\n- #c\n", note["markdown"])

    def test_crlf(self):
        self.assertEqual(body("A\r\n## T\r\nx\r\n  y\r\n"), "# A\n\n## T\n\n- x\n  - y\n")

    def test_headings_without_content_form_a_mindmap(self):
        tree = parse_branches("Ide\n## A\n\n## B")
        self.assertTrue(tree["mindmap"])
        self.assertEqual(tree["sections"], [{"name": "A", "nodes": []}, {"name": "B", "nodes": []}])
        self.assertEqual(parse_branches("Ide\n## Lain-lain")["sections"], [{"name": "Lain-lain", "nodes": []}])

    def test_heading_in_title_line_is_not_a_marker(self):
        self.assertFalse(parse_branches("## Judul\nx")["mindmap"])

    def test_special_titles_are_quoted(self):
        cases = {
            "Fix: bug": '"Fix: bug"',
            'Bilang "halo"': '"Bilang \\"halo\\""',
            "# pagar": '"# pagar"',
            "[kurung]": '"[kurung]"',
            "- strip": '"- strip"',
        }
        for title, quoted in cases.items():
            with self.subTest(title=title):
                md = render_note(f"{title}\n## T\nx", TS)["markdown"]
                self.assertIn(f"title: {quoted}\n", md)
                self.assertIn(f"# {title}\n\n## T\n", md)

    def test_result_keys_are_unchanged(self):
        note = render_note("A #y\n## T\nx", TS)
        self.assertEqual(set(note), {"name", "markdown", "title", "tags"})
        self.assertEqual(note["name"], "2026-11-30-1358-a.md")


class IndentTest(unittest.TestCase):
    def test_tab_counts_as_two_spaces(self):
        self.assertEqual(sections("A\n## T\nx\n\ty\n  z"), {"T": [node("x", node("y"), node("z"))]})

    def test_jump_is_one_level(self):
        self.assertIn("- x\n  - y\n", body("A\n## T\nx\n    y"))

    def test_three_levels(self):
        self.assertIn("- a\n  - b\n    - c\n      - d\n", body("A\n## T\na\n  b\n    c\n      d"))

    def test_dedent_to_middle_level(self):
        self.assertEqual(sections("A\n## T\na\n    b\n  c\n    d"), {"T": [node("a", node("b"), node("c", node("d")))]})

    def test_one_extra_space_nests(self):
        self.assertEqual(sections("A\n## T\na\n  b\n   c"), {"T": [node("a", node("b", node("c")))]})

    def test_single_space_is_top_level(self):
        self.assertEqual(sections("A\n## T\na\n b"), {"T": [node("a"), node("b")]})

    def test_blank_lines_do_not_break_the_tree(self):
        self.assertEqual(sections("A\n## T\na\n\n   \n  b"), {"T": [node("a", node("b"))]})

    def test_orphan_indented_lines_join_the_branch(self):
        self.assertEqual(sections("A\n## T\n    a\n      b\n  c"), {"T": [node("a", node("b")), node("c")]})

    def test_empty_marker_line_hoists_its_children(self):
        self.assertEqual(sections("A\n## T\n-\n  a\n    b"), {"T": [node("a", node("b"))]})

    def test_heading_resets_nesting(self):
        self.assertEqual(sections("A\n## T\na\n## U\n  b"), {"T": [node("a")], "U": [node("b")]})


class PlainNoteTest(unittest.TestCase):
    PLAIN = (
        "Judul\n- a\n  - b",
        "Judul\n  - a\n    - b",
        "Judul\nCatatan: beli susu\nhttps://x.id/a#b",
        "Judul\n\n- a\n\n\n- b  \n",
        "Judul\nt: dulu kode\nl: sekarang teks",
        "t: bukan kode",
        "Judul",
    )

    def test_golden_plain_note(self):
        self.assertEqual(
            render_note("Judul #x\n- a\n  - b\n\n\nCatatan: y", TS)["markdown"],
            '---\ntitle: "Judul"\ncreated: 2026-11-30 13:58\ntags: [x]\n'
            'source: "Judul #x\\n- a\\n  - b\\n\\n\\nCatatan: y"\n---\n\n'
            "# Judul\n\n- a\n  - b\n\n\nCatatan: y\n",
        )

    def test_plain_notes_keep_body_unchanged(self):
        for text in self.PLAIN:
            with self.subTest(text=text):
                self.assertFalse(parse_branches(text)["mindmap"])
                rest = text.split("\n", 1)[1] if "\n" in text else ""
                expected = f"# {text.splitlines()[0]}\n" + (f"\n{rest.strip()}\n" if rest.strip() else "")
                self.assertEqual(body(text), expected)

    def test_plain_tree_still_has_sections(self):
        tree = parse_branches("#x\n- a\n  - b")
        self.assertEqual(tree["idea"], "Tanpa judul")
        self.assertFalse(tree["mindmap"])
        self.assertEqual(tree["sections"], [{"name": "Lain-lain", "nodes": [node("a", node("b"))]}])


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
        self.assertEqual(render_note("A #ai- b", TS)["tags"], ["ai"])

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


class SourceTest(unittest.TestCase):
    def front(self, markdown):
        return markdown.split("\n---\n", 1)[0].split("\n")

    def test_source_line_follows_tags(self):
        lines = self.front(render_note("Judul #x\n- a", TS)["markdown"])
        self.assertEqual(lines[0], "---")
        self.assertEqual(lines[-2], "tags: [x]")
        self.assertEqual(lines[-1], 'source: "Judul #x\\n- a"')

    def test_source_keeps_text_unstripped_but_normalizes_line_ends(self):
        md = render_note("  A\r\nb\rc\n", TS)["markdown"]
        self.assertIn('source: "  A\\nb\\nc\\n"\n', md)

    def test_source_roundtrips_for_plain_and_mindmap_notes(self):
        cases = (
            "Judul #x\n- a\n  - b\n\n\nCatatan: y",
            "Aplikasi\n## Tujuan\nkonsisten\n## Langkah\na\n  b #tag\nbebas",
            'Dia bilang "halo" 🎉\r\n## X\r\nx: y\r\n  https://x.id\r\n',
        )
        for text in cases:
            with self.subTest(text=text):
                markdown = render_note(text, TS)["markdown"]
                meta = read_meta(markdown)
                self.assertEqual(render_note(meta["source"], meta["created"])["markdown"], markdown)

    def test_source_escapes_line_separators(self):
        text = "A B C\u0085D\nE"
        markdown = render_note(text, TS)["markdown"]
        for raw in (" ", " ", "\u0085"):
            self.assertNotIn(raw, markdown.split("\n---\n", 1)[0])
        self.assertIn("\\u2028", markdown)
        self.assertIn("\\u2029", markdown)
        self.assertIn("\\u0085", markdown)
        self.assertEqual(read_meta(markdown)["source"], text)

    def test_source_stays_on_one_line(self):
        markdown = render_note('A "b"\n\tc\\d\n\x0ce', TS)["markdown"]
        source_lines = [line for line in self.front(markdown) if line.startswith("source:")]
        self.assertEqual(len(source_lines), 1)
        self.assertEqual(len(self.front(markdown)), 5)
        self.assertEqual(markdown.splitlines()[:5], self.front(markdown))

    def test_read_meta_returns_created_and_source(self):
        markdown = render_note("Ide\n## T\nx", TS)["markdown"]
        self.assertEqual(read_meta(markdown), {"created": "2026-11-30T13:58", "source": "Ide\n## T\nx"})

    def test_read_meta_none_for_old_format_note(self):
        old = '---\ntitle: "A"\ncreated: 2026-11-30 13:58\ntags: []\n---\n\n# A\n'
        self.assertIsNone(read_meta(old))
        self.assertIsNone(read_meta("# A\n\nsource: \"x\"\n"))
        self.assertIsNone(read_meta('---\ntitle: "A"\nsource: "A"\n---\n'))

    def test_read_meta_none_for_broken_json(self):
        base = '---\ntitle: "A"\ncreated: 2026-11-30 13:58\ntags: []\nsource: SOURCE\n---\n'
        for broken in ('"A', "A", "123", "null"):
            with self.subTest(source=broken):
                self.assertIsNone(read_meta(base.replace("SOURCE", broken)))

    def test_read_meta_ignores_source_line_in_body(self):
        old = '---\ntitle: "A"\ncreated: 2026-11-30 13:58\ntags: []\n---\n\n# A\n\nsource: "palsu"\n'
        self.assertIsNone(read_meta(old))
        markdown = render_note('Asli\nsource: "palsu"', TS)["markdown"]
        self.assertEqual(read_meta(markdown)["source"], 'Asli\nsource: "palsu"')

    def test_read_meta_none_without_closing_fence(self):
        self.assertIsNone(read_meta('---\ncreated: 2026-11-30 13:58\nsource: "A"\n'))

    def test_read_meta_accepts_crlf_file(self):
        markdown = render_note("Ide\n## T\na\n  b", TS)["markdown"]
        self.assertEqual(read_meta(markdown.replace("\n", "\r\n")), read_meta(markdown))


if __name__ == "__main__":
    unittest.main()


class FenceTest(unittest.TestCase):
    def test_heading_inside_fence_is_not_a_branch(self):
        text = "Ide\n## A\n- satu\n```\n## B\nkode\n```\n- dua"
        names = [s["name"] for s in parse_branches(text)["sections"]]
        self.assertEqual(names, ["A"])

    def test_fence_lines_stay_as_nodes_under_current_branch(self):
        text = "Ide\n## A\n```\n## B\n```"
        node_texts = [n["text"] for n in parse_branches(text)["sections"][0]["nodes"]]
        self.assertIn("## B", node_texts)

    def test_tilde_fence_works_too(self):
        text = "Ide\n## A\n~~~\n## B\n~~~\n## C\n- x"
        names = [s["name"] for s in parse_branches(text)["sections"]]
        self.assertEqual(names, ["A", "C"])

    def test_unclosed_fence_swallows_rest(self):
        text = "Ide\n## A\n- x\n```\n## B\n- y"
        names = [s["name"] for s in parse_branches(text)["sections"]]
        self.assertEqual(names, ["A"])

    def test_notes_without_fences_are_unchanged(self):
        text = "Ide\n## A\n- x\n  - y\n## B\n- z"
        self.assertEqual(body(text), "# Ide\n\n## A\n\n- x\n  - y\n\n## B\n\n- z\n")


MOD = "2026-12-02T09:30"


def imp(markdown, filename="catatan.md", modified=MOD, **kw):
    return import_markdown(markdown, filename, modified, **kw)


class ImportMarkdownTest(unittest.TestCase):
    def test_ideavault_note_is_kept_as_is(self):
        md = render_note("Rencana\n## Tujuan\n- naik", "2026-11-30T13:58")["markdown"]
        out = imp(md, "apa-saja.md")
        self.assertEqual(out["kind"], "ideavault")
        self.assertEqual(out["markdown"], md)
        self.assertEqual(out["name"], "2026-11-30-1358-rencana.md")
        self.assertEqual(out["created"], "2026-11-30T13:58")
        self.assertTrue(out["mindmap"])

    def test_ideavault_note_with_crlf_is_normalized_only(self):
        md = render_note("Rencana\n## Tujuan\n- naik", TS)["markdown"]
        out = imp(md.replace("\n", "\r\n"))
        self.assertEqual(out["markdown"], md)

    def test_ideavault_note_with_bom_is_still_recognized(self):
        md = render_note("Rencana\n## Tujuan\n- naik", TS)["markdown"]
        out = imp("﻿" + md)
        self.assertEqual(out["kind"], "ideavault")
        self.assertEqual(out["markdown"], md)

    def test_plain_markdown_becomes_editable(self):
        out = imp("# Rencana\n\n## Tujuan\n- naik\n  - pelan\n")
        self.assertEqual(out["kind"], "converted")
        self.assertEqual(out["title"], "Rencana")
        self.assertEqual(read_meta(out["markdown"])["source"], "Rencana\n\n## Tujuan\n- naik\n  - pelan")
        self.assertTrue(out["mindmap"])

    def test_foreign_frontmatter_is_dropped_and_title_used(self):
        out = imp('---\ntitle: "Judul Lain"\naliases: [x]\n---\n## Tujuan\n- naik\n')
        self.assertEqual(out["title"], "Judul Lain")
        self.assertNotIn("aliases", out["markdown"])

    def test_blank_line_after_frontmatter_is_ignored(self):
        out = imp("---\ntitle: A\n---\n\n# B\nisi")
        self.assertEqual(read_meta(out["markdown"])["source"], "B\nisi")

    def test_quoted_title_with_colon(self):
        self.assertEqual(imp('---\ntitle: "Rapat: Q1"\n---\nisi')["title"], "Rapat: Q1")
        self.assertEqual(imp("---\ntitle: 'Rapat: Q1'\n---\nisi")["title"], "Rapat: Q1")
        self.assertEqual(imp("---\ntitle: Rapat: Q1\n---\nisi")["title"], "Rapat: Q1")

    def test_heading_wins_over_frontmatter_title(self):
        out = imp("---\ntitle: A\n---\n# B\nisi\n")
        self.assertEqual(out["title"], "B")

    def test_heading_with_many_spaces(self):
        out = imp("#    Ide   \nisi")
        self.assertEqual(out["title"], "Ide")
        self.assertEqual(read_meta(out["markdown"])["source"], "Ide   \nisi")

    def test_heading_only_file_is_accepted(self):
        out = imp("# Ide")
        self.assertEqual((out["kind"], out["title"]), ("converted", "Ide"))

    def test_first_line_double_hash_is_not_a_title_marker(self):
        out = imp("## Tujuan\n- naik\n")
        self.assertEqual(read_meta(out["markdown"])["source"], "## Tujuan\n- naik")

    def test_created_from_filename_pattern(self):
        out = imp("# Ide\nisi", "2026-12-01-1305-ide.md")
        self.assertEqual(out["created"], "2026-12-01T13:05")
        self.assertEqual(out["name"], "2026-12-01-1305-ide.md")

    def test_created_falls_back_to_modified(self):
        self.assertEqual(imp("# Ide\nisi", "ide.md")["created"], MOD)

    def test_invalid_time_in_filename_falls_back(self):
        self.assertEqual(imp("# Ide\nisi", "2026-12-01-2599-ide.md")["created"], MOD)
        self.assertEqual(imp("# Ide\nisi", "2026-02-31-1305-ide.md")["created"], MOD)

    def test_reupload_of_stripped_download_gets_same_name(self):
        first = render_note("Ide\n## A\n- x", "2026-12-01T13:05")
        stripped = first["markdown"].split("---\n\n", 1)[1]
        self.assertEqual(imp(stripped, first["name"])["name"], first["name"])

    def test_not_md_is_skipped(self):
        self.assertEqual(imp("# Ide\nisi", "ide.txt"), {"kind": "skipped", "reason": "bukan .md"})

    def test_extension_is_case_insensitive(self):
        self.assertEqual(imp("# Ide\nisi", "IDE.MD")["kind"], "converted")

    def test_blank_and_frontmatter_only_are_skipped(self):
        self.assertEqual(imp("  \n\n")["reason"], "kosong")
        self.assertEqual(imp("---\ntitle: A\n---\n")["reason"], "kosong")

    def test_too_long_is_skipped_with_numbers(self):
        out = imp("# Ide\n" + "x" * 30, max_source=20)
        self.assertEqual(out["kind"], "skipped")
        self.assertIn("terlalu panjang", out["reason"])

    def test_bom_and_crlf(self):
        out = imp("﻿# Ide\r\n## A\r\n- x\r\n")
        self.assertEqual(out["title"], "Ide")
        self.assertTrue(out["mindmap"])

    def test_leading_rule_without_pair_is_content(self):
        out = imp("---\nisi biasa\n")
        self.assertEqual(read_meta(out["markdown"])["source"], "---\nisi biasa")

    def test_unclosed_frontmatter_is_content(self):
        out = imp("---\ntitle: A\nisi\n")
        self.assertIn("title: A", read_meta(out["markdown"])["source"])

    def test_broken_ideavault_source_falls_back_to_conversion(self):
        md = render_note("Ide\nisi", TS)["markdown"].replace('source: "Ide\\nisi"', "source: {rusak")
        self.assertEqual(imp(md)["kind"], "converted")

    def test_ideavault_note_over_limit_is_skipped(self):
        md = render_note("Ide\n" + "x" * 30, TS)["markdown"]
        self.assertEqual(imp(md, max_source=20)["kind"], "skipped")

    def test_tags_come_from_text_only(self):
        out = imp("---\ntags: [a]\n---\n# Ide #b\nisi")
        self.assertEqual(out["tags"], ["b"])
