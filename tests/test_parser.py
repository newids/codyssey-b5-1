import unittest

from mini_redis.parser import ParseError, tokenize


class TestTokenize(unittest.TestCase):
    def test_splits_on_whitespace(self):
        self.assertEqual(tokenize("  SET   a   b "), ["SET", "a", "b"])

    def test_quoted_value_keeps_spaces_and_drops_quotes(self):
        self.assertEqual(tokenize('SET name "Kim Coding"'), ["SET", "name", "Kim Coding"])

    def test_empty_quoted_string_is_a_token(self):
        self.assertEqual(tokenize('SET k ""'), ["SET", "k", ""])

    def test_empty_line_has_no_tokens(self):
        self.assertEqual(tokenize("   "), [])

    def test_unbalanced_quote_raises(self):
        with self.assertRaises(ParseError):
            tokenize('SET k "abc')


if __name__ == "__main__":
    unittest.main()
