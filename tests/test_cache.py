"""Exercise the CLI rules using both controlled time and the real entry point."""

from pathlib import Path
import subprocess
import sys
import unittest

from cache_store import MemoryStore
from main import INTEGER_ERROR, OOM, _reply


class Session:
    """Send parsed commands to the same dispatcher as main.py."""

    def __init__(self) -> None:
        self.now = 100.0
        self.store = MemoryStore(lambda: self.now)

    def command(self, line: str) -> str:
        command, *arguments = line.split(maxsplit=2)
        return _reply(self.store, command, arguments)


class CacheTests(unittest.TestCase):
    def setUp(self) -> None:
        self.session = Session()
        self.command = self.session.command

    def assert_memory(self, used: int, limit: int, evicted: int) -> None:
        expected = f"used_memory:{used}\nmaxmemory:{limit}\nevicted_keys:{evicted}"
        self.assertEqual(self.command("INFO memory"), expected)

    def test_utf8_bytes_overwrite_empty_value_and_delete(self) -> None:
        self.assertEqual(self.command("Config Set MaxMemory +12"), "OK")
        self.assertEqual(self.command('SET 도시 "한강"'), "OK")
        self.assert_memory(12, 12, 0)
        self.assertEqual(self.command('SET 도시 ""'), "OK")
        self.assertEqual(self.command("GET 도시"), '""')
        self.assert_memory(6, 12, 0)
        self.assertEqual(self.command("SET x 🍋"), "OK")
        self.assert_memory(11, 12, 0)
        self.assertEqual(self.command("DEL x"), "(integer) 1")
        self.assert_memory(6, 12, 0)

    def test_limit_shrink_evicts_repeatedly_and_zero_is_unlimited(self) -> None:
        for letter in "abcdef":
            self.assertEqual(self.command(f"SET {letter} 12345"), "OK")
        self.assert_memory(36, 0, 0)
        self.assertEqual(self.command("CONFIG SET maxmemory 12"), "OK")
        self.assert_memory(12, 12, 4)
        self.assertEqual(self.command("DBSIZE"), "(integer) 2")
        for letter in "abcd":
            self.assertEqual(self.command(f"GET {letter}"), "(nil)")
        self.assertEqual(self.command("GET e"), '"12345"')
        self.assertEqual(self.command("GET f"), '"12345"')
        self.assertEqual(self.command("CONFIG SET maxmemory 0"), "OK")
        self.assertEqual(self.command("SET long 1234567890"), "OK")
        self.assert_memory(26, 0, 4)

    def test_invalid_limit_input_keeps_cap_and_values(self) -> None:
        self.command("CONFIG SET maxmemory 12")
        self.command("SET a 12345")
        for invalid in ("-1", "1.5", "1_000", "0xff", "+", "oops"):
            with self.subTest(invalid=invalid):
                self.assertEqual(self.command(f"CONFIG SET maxmemory {invalid}"), INTEGER_ERROR)
                self.assert_memory(6, 12, 0)
        self.assertEqual(self.command("GET a"), '"12345"')

    def test_oom_rejects_new_pairs_and_preserves_existing_value_ttl_and_recency(self) -> None:
        self.command("CONFIG SET maxmemory 12")
        self.command("SET a 12345")
        self.command("SET b 12345")
        self.command("EXPIRE a 20")
        self.assertEqual(self.command("SET oversized 1234567890"), OOM)
        self.assertEqual(self.command("SET a 123456789012"), OOM)
        self.assertEqual(self.command("TTL a"), "(integer) 20")
        self.assertEqual(list(self.session.store._recency), ["b", "a"])
        self.assertEqual(self.command("GET a"), '"12345"')
        self.assert_memory(12, 12, 0)

    def test_get_and_successful_set_refresh_lru(self) -> None:
        for refresh in ("GET a", "SET a 12345"):
            with self.subTest(refresh=refresh):
                command = Session().command
                for line in ("CONFIG SET maxmemory 12", "SET a 12345", "SET b 12345", refresh, "SET c 12345"):
                    command(line)
                self.assertEqual(command("GET b"), "(nil)")
                self.assertEqual(command("GET a"), '"12345"')
                self.assertEqual(command("GET c"), '"12345"')

    def test_other_commands_leave_lru_order_intact(self) -> None:
        neutral = (
            "EXISTS a", "TTL a", "EXPIRE a 60", "DBSIZE", "KEYS", "INFO memory",
            "CONFIG SET maxmemory 12", "GET missing", "DEL missing",
        )
        for check in neutral:
            with self.subTest(check=check):
                command = Session().command
                for line in ("CONFIG SET maxmemory 12", "SET a 12345", "SET b 12345", check, "SET c 12345"):
                    command(line)
                self.assertEqual(command("GET a"), "(nil)")
                self.assertEqual(command("GET b"), '"12345"')

    def test_fifo_uses_first_insertion_and_lru_remains_available(self) -> None:
        self.command("CONFIG SET maxmemory 12")
        self.command("CONFIG SET eviction-policy FIFO")
        for line in ("SET a 12345", "SET b 12345", "SET a 54321", "GET a", "SET c 12345"):
            self.command(line)
        self.assertEqual(self.command("GET a"), "(nil)")
        self.assertEqual(self.command("GET b"), '"12345"')
        self.assertEqual(self.command("CONFIG SET eviction-policy lru"), "OK")
        self.command("SET d 12345")
        self.assertEqual(self.command("GET c"), "(nil)")
        self.assertEqual(self.command("GET b"), '"12345"')
        self.assert_memory(12, 12, 2)

    def test_ttl_positive_ceiling_exact_deadline_and_absent_states(self) -> None:
        self.assertEqual(self.command("TTL note"), "(integer) -2")
        self.command("SET note value")
        self.assertEqual(self.command("TTL note"), "(integer) -1")
        self.assertEqual(self.command("EXPIRE note 2"), "(integer) 1")
        self.session.now += 0.25
        self.assertEqual(self.command("TTL note"), "(integer) 2")
        self.session.now += 0.75
        self.assertEqual(self.command("TTL note"), "(integer) 1")
        self.session.now += 1
        self.assertEqual(self.command("TTL note"), "(integer) -2")
        self.assert_memory(0, 0, 0)

    def test_nonpositive_expire_deletes_and_invalid_seconds_keep_ttl(self) -> None:
        self.assertEqual(self.command("EXPIRE missing 0"), "(integer) 0")
        for seconds in ("0", "-4"):
            self.command("SET note value")
            self.command("EXPIRE note 20")
            self.assertEqual(self.command("EXPIRE note 1.5"), INTEGER_ERROR)
            self.assertEqual(self.command("TTL note"), "(integer) 20")
            self.assertEqual(self.command(f"EXPIRE note {seconds}"), "(integer) 1")
            self.assertEqual(self.command("GET note"), "(nil)")
            self.assert_memory(0, 0, 0)

    def test_repeated_expiry_and_recreated_key_ignore_old_tickets(self) -> None:
        self.command("SET anchor alive")
        self.command("EXPIRE anchor 100")
        self.command("SET a old")
        self.command("EXPIRE a 2")
        self.session.now += 1
        self.command("EXPIRE a 5")
        self.session.now += 1
        self.assertEqual(self.command("TTL a"), "(integer) 4")
        self.assertEqual(self.command("DEL a"), "(integer) 1")
        self.command("SET a new")
        self.command("EXPIRE a 10")
        self.session.now += 4
        self.assertEqual(self.command("GET a"), '"new"')
        self.assertEqual(self.command("TTL a"), "(integer) 6")

    def test_overwrite_and_eviction_remove_original_expiry(self) -> None:
        self.command("SET anchor 0")
        self.command("EXPIRE anchor 100")
        self.command("SET a old")
        self.command("EXPIRE a 2")
        self.command("SET a new")
        self.assertEqual(self.command("TTL a"), "(integer) -1")
        self.command("EXPIRE a 3")
        self.command("GET anchor")
        self.command("CONFIG SET maxmemory 7")
        self.assertEqual(self.command("GET a"), "(nil)")
        self.command("CONFIG SET maxmemory 12")
        self.command("SET a new")
        self.session.now += 3
        self.assertEqual(self.command("GET a"), '"new"')
        self.assert_memory(11, 12, 1)

    def test_expiry_clears_all_due_keys_before_info_without_eviction(self) -> None:
        self.command("CONFIG SET maxmemory 12")
        self.command("SET a 12345")
        self.command("SET b 12345")
        self.command("EXPIRE a 1")
        self.command("EXPIRE b 1")
        self.session.now += 1
        self.assert_memory(0, 12, 0)
        self.assertEqual(self.command("DBSIZE"), "(integer) 0")
        self.assertEqual(self.command("KEYS"), "(empty array)")
        self.assertEqual(self.command("EXISTS a"), "(integer) 0")
        self.assertEqual(self.command("DEL a"), "(integer) 0")
        self.assertEqual(self.command("EXPIRE a 10"), "(integer) 0")
        self.assertEqual(self.command("GET a"), "(nil)")
        self.assertEqual(self.command("SET a 12345"), "OK")
        self.assertEqual(self.command("TTL a"), "(integer) -1")

    def test_due_entries_do_not_displace_live_entries_on_set(self) -> None:
        self.command("CONFIG SET maxmemory 12")
        self.command("SET alive x")
        self.command("SET stale x")
        self.command("EXPIRE stale 1")
        self.session.now += 1
        self.command("SET fresh x")
        self.assertEqual(self.command("GET alive"), '"x"')
        self.assertEqual(self.command("GET stale"), "(nil)")
        self.assert_memory(12, 12, 0)

    def test_long_future_stale_timers_are_compacted(self) -> None:
        self.command("SET a value")
        for seconds in range(100, 300):
            self.command(f"EXPIRE a {seconds}")
        self.assertLessEqual(len(self.session.store._deadlines), 34)
        self.assertEqual(self.command("TTL a"), "(integer) 299")
        self.command("DEL a")
        self.assertEqual(len(self.session.store._deadlines), 0)

    def test_rehash_preserves_node_handles(self) -> None:
        for number in range(80):
            self.command(f"SET k{number:02} x")
        self.command("GET k00")
        self.command("CONFIG SET maxmemory 8")
        self.assertEqual(sorted(self.session.store.keys()), ["k00", "k79"])
        self.assert_memory(8, 8, 78)

    def test_real_entry_point_preserves_prompt_and_exact_reply_text(self) -> None:
        entry = Path(__file__).resolve().parents[1] / "main.py"
        program = b"cOnFiG set maxmemory 6\nSET a 12345\nSET a too-long\nINFO memory\nGET a\nTTL a\nTTL miss\nquit\n"
        done = subprocess.run((sys.executable, "-X", "utf8", "-B", str(entry)), input=program, capture_output=True, check=True, timeout=5)
        actual = done.stdout.decode("utf-8").replace("\r\n", "\n")
        self.assertEqual(done.stderr, b"")
        self.assertEqual(actual, (
            "mini-redis> OK\nmini-redis> OK\n" f"mini-redis> {OOM}\n"
            "mini-redis> used_memory:6\nmaxmemory:6\nevicted_keys:0\n"
            'mini-redis> "12345"\nmini-redis> (integer) -1\nmini-redis> (integer) -2\nmini-redis> '
        ))
