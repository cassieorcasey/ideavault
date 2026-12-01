import unittest

from ideavault.core import (
    DEFAULT_BRANCHES,
    parse_branch_list,
    parse_branches,
    read_meta,
    render_note,
    slugify,
    unique_name,
)

TS = "2026-11-30T13:58"


def node(text, *children):
    return {"text": text, "children": list(children)}


def sections(text, branches=DEFAULT_BRANCHES):
    """{nama bagian: simpul} dari tree, untuk perbandingan ringkas."""
    return {s["name"]: s["nodes"] for s in parse_branches(text, branches)["sections"]}


def body(text, branches=DEFAULT_BRANCHES):
    """Markdown setelah frontmatter."""
    return render_note(text, TS, branches)["markdown"].split("---\n\n", 1)[1]


class ColonAndUrlTest(unittest.TestCase):
    def test_second_colon_stays_in_text(self):
        self.assertEqual(sections("A\nl: rapat: jam 3"), {"Langkah": [node("rapat: jam 3")]})

    def test_url_after_code(self):
        self.assertEqual(sections("A\nl: https://x.id/a:b"), {"Langkah": [node("https://x.id/a:b")]})

    def test_bare_url_is_never_a_code(self):
        text = "A\nt: x\n  https://x.id\nhttp://y.id"
        expected = {
            "Tujuan": [node("x", node("https://x.id"))],
            "Lain-lain": [node("http://y.id")],
        }
        self.assertEqual(sections(text), expected)
        branches = [("t", "Tujuan"), ("https", "Web"), ("http", "Web")]
        self.assertEqual(sections(text, branches), expected)

    def test_unknown_code_on_indented_line_is_kept(self):
        self.assertEqual(sections("A\nt: x\n  Contoh: abc"), {"Tujuan": [node("x", node("Contoh: abc"))]})

    def test_known_code_on_indented_line_is_dropped_and_stays_under_parent(self):
        self.assertEqual(sections("A\nt: x\n  l: y\n  T:z"), {"Tujuan": [node("x", node("y"), node("z"))]})


class CodeMatchingTest(unittest.TestCase):
    def test_case_insensitive_and_no_space_needed(self):
        self.assertEqual(
            sections("A\nT:satu\nL: dua"),
            {"Tujuan": [node("satu")], "Langkah": [node("dua")]},
        )

    def test_question_mark_code(self):
        self.assertEqual(sections("A\n?: jadi?"), {"Pertanyaan terbuka": [node("jadi?")]})

    def test_unknown_code_goes_to_other_verbatim(self):
        self.assertEqual(sections("A\nt: x\nz: y"), {"Tujuan": [node("x")], "Lain-lain": [node("z: y")]})

    def test_space_before_colon_is_not_a_code(self):
        self.assertFalse(parse_branches("A\nt : x", DEFAULT_BRANCHES)["mindmap"])


class BranchListTest(unittest.TestCase):
    def test_parses_in_order(self):
        self.assertEqual(
            parse_branch_list("b: Biaya\n\n t :  Tujuan: utama \r\n"),
            ([("b", "Biaya"), ("t", "Tujuan: utama")], []),
        )

    def test_empty_content(self):
        self.assertEqual(parse_branch_list(""), ([], []))
        self.assertEqual(parse_branch_list("  \n\n"), ([], []))

    def test_bom_is_dropped(self):
        self.assertEqual(parse_branch_list("\ufefft: Tujuan")[0], [("t", "Tujuan")])

    def test_broken_lines_are_reported_with_line_numbers(self):
        branches, warnings = parse_branch_list("tanpa titik dua\n: Nama\ndua kata: N\nx:\nt: Tujuan")
        self.assertEqual(branches, [("t", "Tujuan")])
        self.assertEqual(len(warnings), 4)
        for number, warning in enumerate(warnings, 1):
            self.assertIn(f"baris {number} ", warning)

    def test_duplicate_code_first_wins(self):
        branches, warnings = parse_branch_list("t: Satu\nT: Dua")
        self.assertEqual(branches, [("t", "Satu")])
        self.assertEqual(len(warnings), 1)
        self.assertIn("baris 2", warnings[0])
        self.assertIn("baris 1", warnings[0])

    def test_duplicate_code_in_argument_first_wins(self):
        self.assertEqual(sections("A\nt: x", [("t", "Satu"), ("T", "Dua")]), {"Satu": [node("x")]})

    def test_section_order_follows_branch_list(self):
        tree = parse_branches("A\nz: ?\nt: satu\nl: dua", [("l", "Langkah"), ("t", "Tujuan")])
        self.assertEqual([s["name"] for s in tree["sections"]], ["Langkah", "Tujuan", "Lain-lain"])

    def test_same_name_is_merged(self):
        tree = parse_branches("A\nb: dua\na: satu", [("a", "Sama"), ("b", "Sama")])
        self.assertEqual(
            tree["sections"],
            [{"code": "a", "name": "Sama", "nodes": [node("dua"), node("satu")]}],
        )

    def test_user_branch_named_other_collects_unknown_lines(self):
        tree = parse_branches("A\nbebas\nx: satu\nt: dua", [("x", "Lain-lain"), ("t", "Tujuan")])
        self.assertEqual(
            tree["sections"],
            [
                {"code": "x", "name": "Lain-lain", "nodes": [node("bebas"), node("satu")]},
                {"code": "t", "name": "Tujuan", "nodes": [node("dua")]},
            ],
        )


class IndentTest(unittest.TestCase):
    def test_tab_counts_as_two_spaces(self):
        self.assertEqual(
            sections("A\nt: x\n\ty\n  z"),
            {"Tujuan": [node("x", node("y"), node("z"))]},
        )

    def test_jump_is_one_level(self):
        self.assertIn("- x\n  - y\n", body("A\nt: x\n    y"))

    def test_dedent_to_middle_level(self):
        self.assertEqual(
            sections("A\nt: a\n    b\n  c\n    d"),
            {"Tujuan": [node("a", node("b"), node("c", node("d")))]},
        )

    def test_one_extra_space_nests(self):
        self.assertEqual(sections("A\nt: a\n  b\n   c"), {"Tujuan": [node("a", node("b", node("c")))]})

    def test_single_space_is_top_level(self):
        self.assertEqual(
            sections("A\nt: a\n b\n l: c"),
            {"Tujuan": [node("a")], "Langkah": [node("c")], "Lain-lain": [node("b")]},
        )

    def test_blank_lines_do_not_break_the_tree(self):
        self.assertEqual(sections("A\nt: a\n\n   \n  b"), {"Tujuan": [node("a", node("b"))]})

    def test_orphan_indented_lines_go_to_other(self):
        self.assertEqual(
            sections("A\n    a\n      b\n  c\nt: d"),
            {"Tujuan": [node("d")], "Lain-lain": [node("a", node("b")), node("c")]},
        )

    def test_empty_coded_line_hoists_its_children(self):
        self.assertEqual(
            sections("A\nl:\n  a\n    b\n  c"),
            {"Langkah": [node("a", node("b")), node("c")]},
        )

    def test_empty_indented_node_hoists_its_children(self):
        self.assertEqual(sections("A\nt: a\n  l:\n    b"), {"Tujuan": [node("a", node("b"))]})

    def test_uncoded_top_level_line_keeps_children(self):
        self.assertEqual(
            sections("A\nt: a\nbebas\n  anak"),
            {"Tujuan": [node("a")], "Lain-lain": [node("bebas", node("anak"))]},
        )


class MindMapTitleTest(unittest.TestCase):
    def test_special_titles_are_quoted(self):
        cases = {
            "Fix: bug": '"Fix: bug"',
            'Bilang "halo"': '"Bilang \\"halo\\""',
            "# pagar": '"# pagar"',
            "[kurung]": '"[kurung]"',
            "{kurawal}": '"{kurawal}"',
            "*bintang": '"*bintang"',
            "&dan": '"&dan"',
            "- strip": '"- strip"',
        }
        for title, quoted in cases.items():
            with self.subTest(title=title):
                md = render_note(f"{title}\nt: x", TS, DEFAULT_BRANCHES)["markdown"]
                self.assertIn(f"title: {quoted}\n", md)
                self.assertIn(f"# {title}\n\n## Tujuan\n", md)


class BackwardCompatibilityTest(unittest.TestCase):
    PLAIN = (
        "Judul\n- a\n  - b",
        "Judul\n  - a\n    - b",
        "Judul\nCatatan: beli susu\nhttps://x.id/a#b",
        "Judul\n\n- a\n\n\n- b  \n",
        "Judul\n  t: menjorok saja\n- t: berpenanda",
        "t: bukan kode",
        "Judul",
    )

    def test_golden_plain_note(self):
        self.assertEqual(
            render_note("Judul #x\n- a\n  - b\n\n\nCatatan: y", TS, DEFAULT_BRANCHES)["markdown"],
            '---\ntitle: "Judul"\ncreated: 2026-11-30 13:58\ntags: [x]\n'
            'source: "Judul #x\\n- a\\n  - b\\n\\n\\nCatatan: y"\n---\n\n'
            "# Judul\n\n- a\n  - b\n\n\nCatatan: y\n",
        )

    def test_plain_notes_are_identical_with_or_without_branches(self):
        for text in self.PLAIN:
            with self.subTest(text=text):
                self.assertEqual(render_note(text, TS, DEFAULT_BRANCHES), render_note(text, TS))
                self.assertFalse(parse_branches(text, DEFAULT_BRANCHES)["mindmap"])

    def test_two_arguments_stay_plain(self):
        self.assertTrue(render_note("A\nt: x", TS)["markdown"].endswith("# A\n\nt: x\n"))
        self.assertEqual(render_note("A\nt: x", TS, []), render_note("A\nt: x", TS))

    def test_result_keys_are_unchanged(self):
        note = render_note("A #y\nt: x", TS, DEFAULT_BRANCHES)
        self.assertEqual(set(note), {"name", "markdown", "title", "tags"})
        self.assertEqual(note["name"], "2026-11-30-1358-a.md")


class TreeTest(unittest.TestCase):
    EXAMPLE = (
        "Aplikasi kebiasaan harian\n"
        "t: konsisten 30 hari\n"
        "l: tentukan 3 kebiasaan\n"
        "  pilih tempat catat\n"
        "?: pengingat atau tidak?"
    )

    def test_design_example_markdown(self):
        self.assertEqual(
            body(self.EXAMPLE),
            "# Aplikasi kebiasaan harian\n\n"
            "## Tujuan\n\n- konsisten 30 hari\n\n"
            "## Langkah\n\n- tentukan 3 kebiasaan\n  - pilih tempat catat\n\n"
            "## Pertanyaan terbuka\n\n- pengingat atau tidak?\n",
        )

    def test_exact_tree(self):
        self.assertEqual(
            parse_branches("Ide #x\nl: a\n  b", DEFAULT_BRANCHES),
            {
                "idea": "Ide",
                "mindmap": True,
                "sections": [{"code": "l", "name": "Langkah", "nodes": [node("a", node("b"))]}],
            },
        )

    def test_three_levels(self):
        self.assertIn("- a\n  - b\n    - c\n      - d\n", body("A\nt: a\n  b\n    c\n      d"))

    def test_plain_tree_still_has_sections(self):
        tree = parse_branches("#x\n- a\n  - b", DEFAULT_BRANCHES)
        self.assertEqual(tree["idea"], "Tanpa judul")
        self.assertFalse(tree["mindmap"])
        self.assertEqual(
            tree["sections"],
            [{"code": None, "name": "Lain-lain", "nodes": [node("a", node("b"))]}],
        )

    def test_list_markers_are_not_doubled(self):
        self.assertEqual(
            sections("A\nt: - a\n  - b\n  * l: c\n  + d\n- t: e\n-5 derajat"),
            {
                "Tujuan": [node("a", node("b"), node("c"), node("d"))],
                "Lain-lain": [node("t: e"), node("-5 derajat")],
            },
        )

    def test_tags_stay_in_branches_and_in_frontmatter(self):
        note = render_note("A #a\nt: x #b\n#c\nl:#d", TS, DEFAULT_BRANCHES)
        self.assertEqual(note["tags"], ["a", "b", "c"])
        self.assertIn("- x #b\n", note["markdown"])
        self.assertIn("- #d\n", note["markdown"])
        self.assertIn("## Lain-lain\n\n- #c\n", note["markdown"])

    def test_only_empty_coded_lines_give_title_only(self):
        self.assertEqual(body("A\nt:"), "# A\n")

    def test_crlf(self):
        self.assertEqual(body("A\r\nt: x\r\n  y\r\n"), "# A\n\n## Tujuan\n\n- x\n  - y\n")

    def test_branches_argument_is_not_mutated(self):
        branches = [("t", "Tujuan"), ("T", "Dua")]
        parse_branches("A\nt: x", branches)
        self.assertEqual(branches, [("t", "Tujuan"), ("T", "Dua")])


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

    def test_is_mindmap_without_codes(self):
        self.assertTrue(parse_branches(self.EXAMPLE, DEFAULT_BRANCHES)["mindmap"])

    def test_heading_section_has_no_code(self):
        tree = parse_branches(self.EXAMPLE, DEFAULT_BRANCHES)
        self.assertEqual([s["code"] for s in tree["sections"]], [None, None, None])

    def test_lines_before_first_heading_go_to_other(self):
        self.assertEqual(
            sections("Ide\nawal\n  anak\n## A\nx"),
            {"A": [node("x")], "Lain-lain": [node("awal", node("anak"))]},
        )

    def test_global_codes_are_plain_text(self):
        self.assertEqual(
            sections("Ide\nt: tujuan\n## A\nl: langkah"),
            {"A": [node("l: langkah")], "Lain-lain": [node("t: tujuan")]},
        )

    def test_list_markers_are_dropped(self):
        self.assertEqual(sections("Ide\n## A\n- satu\n  * dua"), {"A": [node("satu", node("dua"))]})

    def test_not_markers(self):
        for line in ("### A", "#tag", "##", "##   ", "  ## A", "##A"):
            with self.subTest(line=line):
                self.assertFalse(parse_branches(f"Ide\n{line}\nx", DEFAULT_BRANCHES)["mindmap"])

    def test_single_space_indent_still_marks(self):
        self.assertEqual(sections("Ide\n ## A\nx"), {"A": [node("x")]})

    def test_name_is_stripped(self):
        self.assertEqual(sections("Ide\n##   A b  \nx"), {"A b": [node("x")]})

    def test_duplicate_names_merge_case_insensitively(self):
        self.assertEqual(
            sections("Ide\n## A\nx\n## B\ny\n## a\nz"),
            {"A": [node("x"), node("z")], "B": [node("y")]},
        )
        names = [s["name"] for s in parse_branches("Ide\n## A\nx\n## B\ny\n## a\nz", DEFAULT_BRANCHES)["sections"]]
        self.assertEqual(names, ["A", "B"])

    def test_empty_heading_is_not_rendered(self):
        self.assertEqual(sections("Ide\n## Kosong\n## A\nx"), {"A": [node("x")]})

    def test_other_comes_last(self):
        names = [s["name"] for s in parse_branches("Ide\nawal\n## A\nx", DEFAULT_BRANCHES)["sections"]]
        self.assertEqual(names, ["A", "Lain-lain"])

    def test_heading_named_other_merges_with_other(self):
        self.assertEqual(sections("Ide\nawal\n## Lain-lain\nx"), {"Lain-lain": [node("awal"), node("x")]})

    def test_tags_in_heading_are_collected(self):
        note = render_note("Ide\n## A #riset\nx", TS, DEFAULT_BRANCHES)
        self.assertEqual(note["tags"], ["riset"])
        self.assertIn("## A #riset\n", note["markdown"])

    def test_crlf(self):
        self.assertEqual(sections("Ide\r\n## A\r\nx"), {"A": [node("x")]})

    def test_without_branches_stays_plain(self):
        self.assertEqual(body("Ide\n## A\nx", None), "# Ide\n\n## A\nx\n")

    def test_independent_of_branch_list(self):
        self.assertEqual(body(self.EXAMPLE), body(self.EXAMPLE, [("x", "Lain")]))

    def test_headings_without_content_stay_plain(self):
        self.assertFalse(parse_branches("Ide\n## A\n\n## B", DEFAULT_BRANCHES)["mindmap"])
        self.assertEqual(body("Ide\n## A\n\n## B"), "# Ide\n\n## A\n\n## B\n")

    def test_heading_in_title_line_is_not_a_marker(self):
        self.assertFalse(parse_branches("## Judul\nx", DEFAULT_BRANCHES)["mindmap"])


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
            ("Judul #x\n- a\n  - b\n\n\nCatatan: y", None),
            ("Aplikasi\nt: konsisten\nl: a\n  b #tag\n?: kapan?\nbebas", DEFAULT_BRANCHES),
            ('Dia bilang "halo" 🎉\r\nt: x: y\r\n  https://x.id\r\n', DEFAULT_BRANCHES),
        )
        for text, branches in cases:
            with self.subTest(text=text):
                markdown = render_note(text, TS, branches)["markdown"]
                meta = read_meta(markdown)
                self.assertEqual(render_note(meta["source"], meta["created"], branches)["markdown"], markdown)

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
        markdown = render_note("Ide\nt: x", TS, DEFAULT_BRANCHES)["markdown"]
        self.assertEqual(read_meta(markdown), {"created": "2026-11-30T13:58", "source": "Ide\nt: x"})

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
        markdown = render_note("Ide\nl: a\n  b", TS, DEFAULT_BRANCHES)["markdown"]
        self.assertEqual(read_meta(markdown.replace("\n", "\r\n")), read_meta(markdown))


if __name__ == "__main__":
    unittest.main()
