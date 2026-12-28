import re
from unittest import TestCase

from xsdata.codegen.patterns import translate


class PatternsTests(TestCase):
    def test_translate(self) -> None:
        cases = {
            r"[A-Z]{3}|\d+": r"[A-Z]{3}|\d+",
            r"a{1,2}b{3,}c?": r"a{1,2}b{3,}c?",
            r"^a$]": r"\^a\$]",
            r"\/\.\n": r"/\.\n",
            r"\s\S": r"[\t\n\r ][^\t\n\r ]",
            r"[^\s]": r"[^\t\n\r ]",
            r"[\sa]": r"[\t\n\r a]",
            r"[\d\s]": r"[\d\t\n\r ]",
            r"[^\d]\p{Nd}\P{Nd}": r"[^\d]\d\D",
            r"[a-z-[aeiou]]": "[b-df-hj-np-tv-z]",
            r"[^a-[b]]": r"[^ab]",
            r"[a-c-[b-[b]]]": "[a-c]",
            r"[a-[a]]": r"[^\x00-\ud7ff\ue000-\U0010ffff]",
            r"[\t-\r]": r"[\t-\r]",
            r"[-a-c-e-]": r"[-a-c-e-]",
            r"[a^&&\&~]": r"[\&\^a\~]",
            r"\p{L}": r"[^\W\d_]",
            r"[\p{L}\p{N}]": r"[^\W_]",
            r"[\p{L}_-]": r"(?:[^\W\d]|[\-])",
            r"[\p{L}\p{N}_.]": r"[\w.]",
            r"\p{IsGreek}": r"[\u0370-\u03ff]",
            r"\P{IsBasicLatin}": r"[^\x00-\x7f]",
            r"[\p{IsPrivateUse}]": (
                r"[\ue000-\uf8ff\U000f0000-\U000ffffd\U00100000-\U0010fffd]"
            ),
        }
        for pattern, expected in cases.items():
            with self.subTest(pattern=pattern):
                self.assertEqual(f"^(?:{expected})$", translate(pattern))

    def test_translate_matches(self) -> None:
        cases = {
            r"a|b": ("a", "b"),
            r"\w+": ("été", "a+b", "5€", "हिन्दी"),
            r"[\w.]+": ("a.b", "5€"),
            r"\W": ("_", " ", "-", "،"),
            r"[^\w]": ("_", "،"),
            r"\i\c*": ("a:b-1", "_é", "a·b"),
            r"[\i-[:]][\c-[:]]*": ("a-1", "é.x"),
            r"\I\C": ("1 ",),
            r"\p{Lu}\p{Ll}\P{L}": ("Éa1",),
            r"[^\p{L}]": ("1", "½"),
            r"[\w-[\d]]": ("a", "+"),
        }
        for pattern, values in cases.items():
            for value in values:
                with self.subTest(pattern=pattern, value=value):
                    self.assertIsNotNone(re.search(translate(pattern), value))

    def test_translate_does_not_match(self) -> None:
        cases = {
            r"a|b": ("ab", "xb", "ax"),
            r"\w+": ("a_b", "a b", "a-b"),
            r"\W": ("a", "+"),
            r"[^\w]": ("a", "+"),
            r"\i\c*": ("1a", "a b"),
            r"[\i-[:]][\c-[:]]*": ("a:b", ":"),
            r"\I\C": ("a ", "1a"),
            r"\p{Lu}\p{Ll}\P{L}": ("éa1", "Éab"),
            r"[^\p{L}]": ("a", "é"),
            r"[\w-[\d]]": ("1", "٣"),
        }
        for pattern, values in cases.items():
            for value in values:
                with self.subTest(pattern=pattern, value=value):
                    self.assertIsNone(re.search(translate(pattern), value))

    def test_translate_raises_error(self) -> None:
        cases = {
            r"a{,3}": "Invalid quantifier {,3}",
            r"a{1": "Invalid quantifier {1",
            r"a*?": "Invalid quantifier ?",
            r"a{2}+": "Invalid quantifier +",
            r"(?:a)": "Invalid quantifier ?",
            r"a{9999999999999}": "the repetition number is too large",
            r"(a": "missing ), unterminated subpattern at position 1",
            r"\b": r"Invalid escape \b",
            "\\": "Invalid escape \\",
            r"\p{Foo}": "Unknown unicode property Foo",
            r"\p{IsFoo}": "Unknown unicode property IsFoo",
            r"[]": "Invalid ] in a character class",
            r"[a": "Unterminated character class",
            r"[a-[b]c]": "Invalid class subtraction",
            r"[z-a]": "Invalid range z-a",
            r"[a-\d]": r"Invalid range a-\d",
        }
        for pattern, message in cases.items():
            with self.subTest(pattern=pattern):
                with self.assertRaises(ValueError) as cm:
                    translate(pattern)
                self.assertEqual(message, str(cm.exception))
