from unittest import TestCase

from xsdata.formats.dataclass.models.generics import AnyElement
from xsdata.utils import docstrings


class DocstringsTests(TestCase):
    def test_plain_text(self) -> None:
        content = ["a < b, ", AnyElement(qname="b", text="bold", tail=" & c\n\nd")]
        self.assertEqual("a < b, bold & c\n\nd", docstrings.plain_text(content))

    def test_plain_text_separates_inline_elements(self) -> None:
        content = [
            AnyElement(qname="b", children=[AnyElement(qname="i", text="x")]),
            AnyElement(qname="i", text="y", tail=", z"),
        ]
        self.assertEqual("x y, z", docstrings.plain_text(content))

    def test_plain_text_with_html(self) -> None:
        url = "https://a.b/c"
        content = [
            AnyElement(qname="{http://www.w3.org/1999/xhtml}h1", text="Title"),
            AnyElement(
                qname="p",
                text="See ",
                children=[
                    AnyElement(
                        qname="a", text="c", tail=", ", attributes={"href": url}
                    ),
                    AnyElement(
                        qname="a", text=url, tail=", ", attributes={"href": url}
                    ),
                    AnyElement(qname="a", text="top", attributes={"href": "#top"}),
                ],
            ),
            AnyElement(
                qname="ul",
                children=[
                    AnyElement(qname="li", children=[AnyElement(qname="p", text="x")]),
                    AnyElement(qname="li", text="y\n z"),
                ],
            ),
        ]
        blocks = docstrings.split_blocks(docstrings.plain_text(content))
        expected = ["Title", f"See c ({url}), {url}, top", "- x", "- y z"]
        self.assertEqual(expected, blocks)

    def test_plain_text_with_definition_lists(self) -> None:
        items = [AnyElement(qname="li", text="d"), AnyElement(qname="li", text="e")]
        content = [
            AnyElement(
                qname="dl",
                children=[
                    AnyElement(qname="dt", children=[AnyElement(qname="tt", text="a")]),
                    AnyElement(qname="dd", children=[AnyElement(qname="p", text="b")]),
                    AnyElement(qname="dd", text="c"),
                    AnyElement(qname="dt", text="f"),
                    AnyElement(
                        qname="dd",
                        text="g:",
                        children=[AnyElement(qname="ul", children=items)],
                    ),
                ],
            )
        ]
        blocks = docstrings.split_blocks(docstrings.plain_text(content))
        self.assertEqual(["a: b", "c", "f: g:", "- d", "- e"], blocks)

    def test_plain_text_with_fields(self) -> None:
        name = AnyElement(qname="{a}Name", text="Amount. Type")
        content = [AnyElement(qname="{a}Component", children=[name])]
        self.assertEqual("Amount. Type", docstrings.plain_text(content).strip())

        content[0].children.append(
            AnyElement(qname="{a}Definition", text="An\n amount")
        )
        self.assertEqual(
            "- Name: Amount. Type\n- Definition: An amount",
            docstrings.plain_text(content).strip(),
        )

    def test_plain_text_keeps_examples(self) -> None:
        year = AnyElement(qname="year", text="1 & 2", attributes={"type": "print"})
        issue = AnyElement(qname="issue", children=[year])
        example = '<issue> <year type="print">1 &amp; 2</year> </issue>'

        content = ["Example: ", issue, issue]
        expected = f"Example: {example} {example}"
        blocks = docstrings.split_blocks(docstrings.plain_text(content))
        self.assertEqual([expected], blocks)

        issue.tail = " is an example"
        expected = f"{example} is an example"
        blocks = docstrings.split_blocks(docstrings.plain_text([issue]))
        self.assertEqual([expected], blocks)

    def test_plain_text_keeps_elements_with_only_attributes(self) -> None:
        content = [AnyElement(qname="year", attributes={"type": "print"})]
        self.assertEqual('<year type="print"/>', docstrings.plain_text(content))

        content = [AnyElement(qname="year")]
        self.assertEqual("", docstrings.plain_text(content).strip())

    def test_clean(self) -> None:
        text = ' a\\b  \n\n\n\n """c""" '
        self.assertEqual("a\\\\b\n\n'''c'''", docstrings.clean(text))
        self.assertEqual("a\\b\n\n'''c'''", docstrings.clean(text, escape=False))
        self.assertEqual("", docstrings.clean(None))

    def test_split_blocks(self) -> None:
        text = "a\n  b\n \nc:\n - d\n   e\n - f\n\n1. g\n2) h\n\n"
        expected = ["a b", "c:", "- d e", "- f", "1. g", "2) h"]
        self.assertEqual(expected, docstrings.split_blocks(text))

    def test_split_blocks_ignores_single_markers(self) -> None:
        self.assertEqual(["a - b"], docstrings.split_blocks("a\n- b"))

    def test_split_blocks_joins_stray_punctuation(self) -> None:
        self.assertEqual(["a .", "b"], docstrings.split_blocks("a\n\n.\n\nb"))

    def test_split_summary(self) -> None:
        cases = {
            "One. Two. Three": ["One.", "Two. Three"],
            "One (e.g. Two). Three": ["One (e.g. Two).", "Three"],
            "One, i.e. Two": ["One, i.e. Two"],
            "- One. Two": ["- One. Two"],
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(expected, docstrings.split_summary([text]))

        self.assertEqual([], docstrings.split_summary([]))

    def test_end_sentence(self) -> None:
        self.assertEqual(["a", "b."], docstrings.end_sentence(["a", "b"]))
        self.assertEqual(["a", "- b"], docstrings.end_sentence(["a", "- b"]))

    def test_unwrap(self) -> None:
        text = "a\\b\n c\n\nd:\n- e\n  f\n- g"
        self.assertEqual("a\\b c\n\nd:\n\n- e f\n- g", docstrings.unwrap(text))
        self.assertEqual("", docstrings.unwrap(None))

    def test_wrap(self) -> None:
        blocks = ["aa bb cc", "- dd ee ff", "- gg", "hh"]
        expected = "aa bb\ncc\n\n- dd ee\n  ff\n- gg\n\nhh"
        self.assertEqual(expected, docstrings.wrap(blocks, 7))

        expected = "aa bb cc\n\n  - dd ee\n    ff\n  - gg\n\n  hh"
        self.assertEqual(expected, docstrings.wrap(blocks, 9, "  "))
