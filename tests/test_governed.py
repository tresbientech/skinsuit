"""Run as `python3 -m unittest discover -s tests` from the repo root."""

import pathlib
import sys
import unittest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parents[1] / "skills" / "skinsuit" / "scripts"))
import governed  # noqa: E402

try:
    from markdown_it import MarkdownIt
except ImportError:
    MarkdownIt = None

TELL = "The cache serves as a fallback."

# Texts where flat and markdown-it read the same lines.
PARITY = [
    f"Before.\n\n    {TELL}\n\nAfter.",
    f"Before.\n\n\t{TELL}\n\nAfter.",
    f"- Build the cache.\n\n    {TELL}",
    f"1)\n   Build the cache.\n\n    {TELL}",
    f"# Steps\n\n- [ ] Build the cache.\n\n    {TELL}",
    f"- One.\n  - Two.\n\n      {TELL}",
    f"Steps:\n\n- One.\n\nDone.\n\n    {TELL}",
    f"<https://ci.example.com/run/42>\n- **Status:** {TELL}",
    f"Before.\n<span>\n{TELL}",
    f"Before.\n\n<div>\n{TELL}\n</div>\n\nAfter.",
    f"Before.\n<!-- {TELL}\nmore -->\nAfter.",
    f"````\n```\n{TELL}\n````\nAfter.",
    f"- ```sh\n  {TELL}\n  ```\nAfter.",
    f"```make``` runs.\n{TELL}",
    f"Before.\n\n> {TELL}\n\nAfter.",
    f"Before.\n~~~\n{TELL}",
    f"Open a fence with:\n\n    ```python\n\n{TELL}\n\n## Next\n\n{TELL}",
    f"Intro\n    ```\n{TELL}",
    f"Intro\n    > {TELL}",
    f"Intro\n    # {TELL}",
    f"<!DOCTYPE html>\n{TELL}",
    f"<?xml version=1.0?>\n{TELL}",
    f"<! {TELL}",
    f"<pre>\ncode\n</pre>\n{TELL}",
    f"<script>\nx()\n</script>\n{TELL}",
    f"<style>\ncode\n</textarea>\n{TELL}\n</style>",
    f"Intro.\n\n<the cache serves as a fallback, and more>\n{TELL}",
    f"Intro.\n\n<div class=\"note\" hidden>\n{TELL}\n</div>\n\nAfter.",
]


def read(text):
    """The source lines that have text in the flat text."""
    flat, lines = governed.flat(text)
    return [number for line, number in zip(flat.split("\n"), lines) if line.strip()]


class FlatTest(unittest.TestCase):
    def test_fence_is_exempt(self):
        self.assertEqual(governed.flat(f"Before.\n```\n{TELL}\n```\nAfter."), ("Before.\n\nAfter.", [1, 2, 5]))

    def test_fence_without_an_end_is_exempt_to_the_last_line(self):
        self.assertEqual(governed.flat(f"Before.\n~~~\n{TELL}"), ("Before.\n", [1, 2]))

    def test_fence_ends_at_a_run_as_long_as_its_opening_run(self):
        self.assertEqual(read(f"````\n```\n{TELL}\n````\nAfter."), [5])

    def test_fence_on_the_line_of_a_list_marker_is_exempt(self):
        self.assertEqual(read(f"- ```sh\n  {TELL}\n  ```\nAfter."), [4])

    def test_backticks_around_text_on_one_line_open_no_fence(self):
        self.assertEqual(read(f"```make``` runs.\n{TELL}"), [1, 2])

    def test_front_matter_is_exempt(self):
        text = f"---\nname: draft\n# a comment\n\ndescription: {TELL}\n---\nBody."
        self.assertEqual(governed.flat(text), ("\nBody.", [1, 7]))

    def test_reply_between_two_rules_is_read(self):
        self.assertEqual(read(f"---\n{TELL}\n---\nAfter."), [1, 2, 3, 4])

    def test_reply_with_a_label_between_two_rules_is_read(self):
        self.assertIn(TELL, governed.flat(f"---\nNote: the build failed.\n{TELL}\n---")[0])

    def test_front_matter_with_a_line_of_prose_is_read(self):
        self.assertIn(TELL, governed.flat(f"---\nname: draft\n{TELL}\n---")[0])

    def test_html_comment_is_exempt(self):
        self.assertEqual(read(f"Before.\n<!-- {TELL}\nmore -->\nAfter."), [1, 4])

    def test_html_block_is_exempt(self):
        self.assertEqual(read(f"Before.\n\n<div>\n{TELL}\n</div>\n\nAfter."), [1, 7])

    def test_line_with_an_autolink_is_read(self):
        self.assertEqual(read(f"<https://ci.example.com/run/42>\n- **Status:** {TELL}"), [1, 2])

    def test_tag_line_inside_a_paragraph_is_read(self):
        self.assertEqual(read(f"Before.\n<span>\n{TELL}"), [1, 2, 3])

    def test_declaration_ends_on_its_own_line(self):
        for text in (f"<!DOCTYPE html>\n{TELL}", f"<?xml version=1.0?>\n{TELL}"):
            with self.subTest(text):
                self.assertEqual(read(text), [2])

    def test_pre_block_ends_at_its_closing_tag(self):
        self.assertEqual(read(f"<pre>\ncode\n</pre>\n{TELL}"), [4])
        self.assertEqual(read(f"<style>\ncode\n</textarea>\n{TELL}\n</style>"), [4, 5])

    def test_prose_between_angle_brackets_is_read(self):
        self.assertEqual(read(f"Intro.\n\n<the cache serves as a fallback, and more>\n{TELL}"), [1, 3, 4])
        self.assertEqual(read(f"<! {TELL}"), [1])

    def test_indented_fence_line_is_indented_code(self):
        self.assertEqual(read(f"Open a fence with:\n\n    ```python\n\n{TELL}\n\n## Next\n\n{TELL}"), [1, 5, 9])

    def test_indented_line_inside_a_paragraph_is_read(self):
        for line in ("```", f"> {TELL}", f"# {TELL}"):
            with self.subTest(line):
                self.assertEqual(read(f"Intro\n    {line}\n{TELL}"), [1, 2, 3])

    def test_indented_code_is_exempt(self):
        self.assertEqual(read(f"Before.\n\n    {TELL}\n\n\tmore\n\nAfter."), [1, 7])

    def test_indented_paragraph_of_a_list_item_is_read(self):
        self.assertEqual(read(f"- Build the cache.\n\n    {TELL}"), [1, 3])

    def test_indented_paragraph_under_a_bare_marker_is_read(self):
        self.assertEqual(read(f"1)\n   Build the cache.\n\n    {TELL}"), [1, 2, 4])

    def test_indented_code_after_the_end_of_a_list_is_exempt(self):
        self.assertEqual(read(f"- One.\n\nDone.\n\n    {TELL}"), [1, 3])

    def test_blockquote_line_is_exempt(self):
        self.assertEqual(read(f"Before.\n> {TELL}\nAfter."), [1, 3])

    def test_heading_is_exempt(self):
        self.assertEqual(governed.flat(f"# {TELL}\nBody."), ("\nBody.", [1, 2]))

    def test_inline_code_is_one_space(self):
        self.assertEqual(governed.flat("The `serves as` phrase.")[0], "The   phrase.")

    def test_a_quotation_is_one_space(self):
        for text in ('The "serves as" phrase.', "The “serves as” phrase.", "The «serves as» phrase."):
            with self.subTest(text=text):
                self.assertEqual(governed.flat(text)[0], "The   phrase.")

    def test_single_quotes_and_unclosed_quotes_stay(self):
        self.assertEqual(governed.flat("It doesn’t ‘serve as’ a base.")[0], "It doesn't ‘serve as' a base.")
        self.assertEqual(governed.flat('The "serves\nas" phrase.')[0], 'The "serves\nas" phrase.')

    def test_run_of_exempt_lines_is_one_empty_line(self):
        text = "The script runs, no guessing\n# Log\n> Build log\n> Exit 0"
        self.assertEqual(governed.flat(text), ("The script runs, no guessing\n", [1, 2]))

    def test_crlf_line_ends(self):
        self.assertEqual(governed.flat(f"Before.\r\n```\r\n{TELL}\r\n```\r\nAfter.")[0], "Before.\n\nAfter.")

    def test_flat_folds_width_apostrophe_and_eszett_and_keeps_the_line_map(self):
        flat, lines = governed.flat("\uff21\uff29\nl\u2019id\u00e9e\n\nStra\u00dfe")
        self.assertEqual(flat, "AI\nl'id\u00e9e\n\nStrasse")
        self.assertEqual(lines, [1, 2, 3, 4])

    def test_flat_has_the_source_line_of_each_line(self):
        text = "---\nname: draft\n---\nOne.\n```\ncode\n```\nTwo.\n"
        self.assertEqual(governed.flat(text), ("\nOne.\n\nTwo.\n", [1, 4, 5, 8, 9]))

    @unittest.skipIf(MarkdownIt is None, "markdown-it is not installed")
    def test_flat_reads_the_lines_that_markdown_it_reads(self):
        md = MarkdownIt("commonmark")
        for text in PARITY:
            with self.subTest(text):
                exempt = set()
                for tok in md.parse(text):
                    if tok.type in ("fence", "code_block", "html_block", "blockquote_open", "heading_open"):
                        exempt.update(range(tok.map[0] + 1, tok.map[1] + 1))
                lines = enumerate(text.split("\n"), 1)
                self.assertEqual(read(text), [n for n, line in lines if line.strip() and n not in exempt])


class SectionsTest(unittest.TestCase):
    def sections(self, text):
        return [(first, body.strip()) for first, body in governed.sections(text)]

    def test_section_starts_at_line_1_and_at_each_heading(self):
        text = "Intro.\n\n# One\n\nFirst body.\n\n## Two\n\nSecond body.\n"
        self.assertEqual(self.sections(text), [(1, "Intro."), (3, "First body."), (7, "Second body.")])

    def test_inline_code_is_the_word_code(self):
        self.assertEqual(self.sections("The `run` command exits."), [(1, "The CODE command exits.")])

    def test_exempt_run_is_one_empty_line(self):
        self.assertEqual(governed.sections("One.\n```\ncode\n```\n> quote\nTwo."), [(1, "One.\n\nTwo.")])

    def test_fence_comment_stays_in_one_section(self):
        text = "# Title\n\nText.\n\n```sh\n# comment\nThe class serves as a base.\n```\n\nMore.\n"
        (first, body), = governed.sections(text)
        self.assertEqual((first, body.split()), (1, ["Text.", "More."]))

    def test_section_without_text_is_left_out(self):
        self.assertEqual(self.sections("# One\n\n```\ncode\n```\n\n# Two\n\nBody."), [(7, "Body.")])


if __name__ == "__main__":
    unittest.main()
