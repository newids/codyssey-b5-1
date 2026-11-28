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

    def test_escaped_quote_inside_quotes(self):
        self.assertEqual(tokenize(r'SET q "he said \"hi\""'), ["SET", "q", 'he said "hi"'])

    def test_escaped_backslash_inside_quotes(self):
        self.assertEqual(tokenize(r'SET p "C:\\dir"'), ["SET", "p", "C:\\dir"])

    def test_other_backslash_sequences_are_kept_literally(self):
        self.assertEqual(tokenize(r'SET k "a\nb"'), ["SET", "k", "a\\nb"])

    def test_quote_in_middle_of_token_is_literal(self):
        self.assertEqual(tokenize('SET k a"b'), ["SET", "k", 'a"b'])

    def test_closing_quote_must_be_followed_by_space(self):
        with self.assertRaises(ParseError):
            tokenize('SET k "ab"c')

    def test_trailing_backslash_inside_quotes_is_unbalanced(self):
        with self.assertRaises(ParseError):
            tokenize('SET k "abc\\')


if __name__ == "__main__":
    unittest.main()
