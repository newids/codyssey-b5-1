import unittest

from mini_redis.commands import execute, parse_int
from mini_redis.parser import tokenize
from mini_redis.store import MiniRedis
from tests.fake_clock import FakeClock


class CommandTestCase(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.db = MiniRedis(clock=self.clock)

    def run_cmd(self, line):
        return execute(self.db, tokenize(line))


class TestStringCommands(CommandTestCase):
    def test_set_get_quoted_value(self):
        self.assertEqual(self.run_cmd('SET name "Kim Coding"'), "OK")
        self.assertEqual(self.run_cmd("GET name"), '"Kim Coding"')

    def test_get_escapes_quotes_and_backslashes_in_output(self):
        self.run_cmd(r'SET q "he said \"hi\" C:\\dir"')
        self.assertEqual(self.db.get("q"), 'he said "hi" C:\\dir')
        self.assertEqual(self.run_cmd("GET q"), r'"he said \"hi\" C:\\dir"')

    def test_get_missing_is_nil(self):
        self.assertEqual(self.run_cmd("GET nope"), "(nil)")

    def test_del_exists_dbsize(self):
        self.run_cmd("SET a 1")
        self.assertEqual(self.run_cmd("EXISTS a"), "(integer) 1")
        self.assertEqual(self.run_cmd("DBSIZE"), "(integer) 1")
        self.assertEqual(self.run_cmd("DEL a"), "(integer) 1")
        self.assertEqual(self.run_cmd("DEL a"), "(integer) 0")
        self.assertEqual(self.run_cmd("EXISTS a"), "(integer) 0")
        self.assertEqual(self.run_cmd("DBSIZE"), "(integer) 0")

    def test_keys_numbered_and_empty(self):
        self.assertEqual(self.run_cmd("KEYS"), "(empty array)")
        self.run_cmd("SET a 1")
        self.assertEqual(self.run_cmd("KEYS"), '1. "a"')

    def test_commands_are_case_insensitive(self):
        self.assertEqual(self.run_cmd("set a 1"), "OK")
        self.assertEqual(self.run_cmd("gEt a"), '"1"')

    def test_empty_tokens_return_empty_output(self):
        self.assertEqual(execute(self.db, []), "")


class TestMemoryCommands(CommandTestCase):
    def test_mission_example_info_memory(self):
        self.assertEqual(self.run_cmd("CONFIG SET maxmemory 30"), "OK")
        self.run_cmd('SET user:1 "Alice"')
        self.run_cmd('SET user:2 "Bob"')
        self.run_cmd('SET user:3 "Charlie"')
        self.assertEqual(self.run_cmd("GET user:1"), "(nil)")
        self.assertEqual(
            self.run_cmd("INFO memory"), "used_memory:22\nmaxmemory:30\nevicted_keys:1"
        )
        self.assertEqual(self.run_cmd("INFO"), self.run_cmd("INFO MEMORY"))

    def test_config_get_maxmemory(self):
        self.run_cmd("CONFIG SET maxmemory 100")
        self.assertEqual(self.run_cmd("CONFIG GET maxmemory"), '1) "maxmemory"\n2) "100"')
        self.assertEqual(self.run_cmd("CONFIG GET other"), "(empty array)")

    def test_info_unknown_section_is_empty(self):
        self.assertEqual(self.run_cmd("INFO server"), '""')

    def test_config_errors(self):
        self.assertEqual(
            self.run_cmd("CONFIG SET maxmemory abc"),
            "(error) ERR value is not an integer or out of range",
        )
        self.assertEqual(
            self.run_cmd("CONFIG SET maxmemory -1"),
            "(error) ERR value is not an integer or out of range",
        )
        self.assertIn("Unsupported CONFIG parameter", self.run_cmd("CONFIG SET foo 1"))
        self.assertIn("wrong number of arguments", self.run_cmd("CONFIG SET maxmemory"))
        self.assertIn("unknown subcommand", self.run_cmd("CONFIG RESET"))
        self.assertEqual(
            self.run_cmd("CONFIG"), "(error) ERR wrong number of arguments for 'CONFIG' command"
        )


class TestTTLCommands(CommandTestCase):
    def test_expire_ttl_flow(self):
        self.run_cmd("SET user:2 Bob")
        self.assertEqual(self.run_cmd("EXPIRE user:2 3"), "(integer) 1")
        self.clock.advance(0.5)
        self.assertEqual(self.run_cmd("TTL user:2"), "(integer) 2")
        self.clock.advance(3)
        self.assertEqual(self.run_cmd("GET user:2"), "(nil)")
        self.assertEqual(self.run_cmd("TTL user:2"), "(integer) -2")

    def test_ttl_without_expire_and_missing(self):
        self.run_cmd("SET k v")
        self.assertEqual(self.run_cmd("TTL k"), "(integer) -1")
        self.assertEqual(self.run_cmd("EXPIRE nope 10"), "(integer) 0")

    def test_dbsize_excludes_expired_keys(self):
        self.run_cmd("SET a 1")
        self.run_cmd("SET b 1")
        self.run_cmd("EXPIRE a 1")
        self.clock.advance(1)
        self.assertEqual(self.run_cmd("DBSIZE"), "(integer) 1")

    def test_expire_non_integer_is_error(self):
        self.run_cmd("SET k v")
        self.assertEqual(
            self.run_cmd("EXPIRE k 3.5"), "(error) ERR value is not an integer or out of range"
        )


class TestErrors(CommandTestCase):
    def test_unknown_command_uses_original_name(self):
        self.assertEqual(self.run_cmd("HELLO"), "(error) ERR unknown command 'HELLO'")

    def test_wrong_number_of_arguments(self):
        for line, name in (("GET", "GET"), ("set a", "set"), ("DEL a b", "DEL"),
                           ("DBSIZE x", "DBSIZE"), ("KEYS *", "KEYS"), ("TTL", "TTL"),
                           ("EXPIRE a", "EXPIRE"), ("EXISTS", "EXISTS"), ("INFO a b", "INFO")):
            self.assertEqual(
                self.run_cmd(line),
                "(error) ERR wrong number of arguments for '{}' command".format(name),
            )

    def test_oom_error(self):
        self.run_cmd("CONFIG SET maxmemory 30")
        self.assertEqual(
            self.run_cmd('SET big "' + "a" * 36 + '"'),
            "(error) OOM command not allowed when used_memory > 'maxmemory'",
        )
        self.assertEqual(self.run_cmd("EXISTS big"), "(integer) 0")


class TestParseInt(unittest.TestCase):
    def test_accepts_plain_integers(self):
        self.assertEqual(parse_int("42"), 42)
        self.assertEqual(parse_int("-7"), -7)
        self.assertEqual(parse_int("0"), 0)

    def test_rejects_non_strict_forms(self):
        for text in ("", "-", "abc", "3.5", " 5", "1_000", "+5", "١٢", "99999999999999999999"):
            with self.assertRaises(ValueError, msg=text):
                parse_int(text)


if __name__ == "__main__":
    unittest.main()
