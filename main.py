"""Run the original mini-redis prompt with memory caps and key expiry."""

from json import dumps
from re import fullmatch

from cache_store import MemoryStore

PROMPT = "mini-redis> "
INTEGER_ERROR = "(error) ERR value is not an integer or out of range"
OOM = "(error) OOM command not allowed when used_memory > 'maxmemory'"


def _wrong_arguments(command: str) -> str:
    return f"(error) ERR wrong number of arguments for '{command}' command"


def _parse_value(text: str) -> str | None:
    """Accept one token or one pair of double quotes around the whole value."""
    if text.startswith('"'):
        if len(text) >= 2 and text.find('"', 1) == len(text) - 1:
            return text[1:-1]
        return None
    return text if len(text.split()) == 1 else None


def _parse_integer(text: str) -> int | None:
    """Parse a signed decimal integer and reject Python-specific number spellings."""
    if not fullmatch(r"[+-]?[0-9]+", text):
        return None
    try:
        return int(text)
    except ValueError:
        return None


def _config_reply(store: MemoryStore, entered: str, arguments: list[str]) -> str:
    """Set a memory cap or switch the eviction criterion."""
    if len(arguments) != 2 or arguments[0].upper() != "SET":
        return _wrong_arguments(entered)
    option_value = arguments[1].split()
    if len(option_value) != 2:
        return _wrong_arguments(entered)
    option, value = option_value
    if option.lower() == "maxmemory":
        limit = _parse_integer(value)
        if limit is None or limit < 0:
            return INTEGER_ERROR
        store.set_limit(limit)
        return "OK"
    if option.lower() == "eviction-policy":
        policy = value.lower()
        if policy == "lru" or policy == "fifo":
            store.set_policy(policy)
            return "OK"
        return "(error) ERR eviction policy must be lru or fifo"
    return f"(error) ERR unsupported CONFIG SET parameter '{option}'"


def _reply(store: MemoryStore, entered: str, arguments: list[str]) -> str:
    """Clear expired data before dispatch and compact obsolete timers afterward."""
    now = store.begin_command()
    result = _dispatch(store, entered, arguments, now)
    store.compact_timers()
    return result


def _dispatch(store: MemoryStore, entered: str, arguments: list[str], now: int) -> str:
    """Run one command and preserve the entered spelling in errors."""
    command = entered.upper()
    if command == "SET":
        if len(arguments) != 2:
            return _wrong_arguments(entered)
        value = _parse_value(arguments[1])
        if value is None:
            return _wrong_arguments(entered)
        return "OK" if store.put(arguments[0], value) else OOM

    if command == "GET" or command == "DEL" or command == "EXISTS" or command == "TTL":
        if len(arguments) != 1:
            return _wrong_arguments(entered)
        key = arguments[0]
        if command == "GET":
            value = store.get(key)
            return "(nil)" if value is None else dumps(value, ensure_ascii=False)
        if command == "TTL":
            return f"(integer) {store.ttl(key, now)}"
        found = store.delete(key) if command == "DEL" else store.exists(key)
        return f"(integer) {int(found)}"

    if command == "DBSIZE" or command == "KEYS":
        if arguments:
            return _wrong_arguments(entered)
        if command == "DBSIZE":
            return f"(integer) {len(store)}"
        lines = (f"{number}. {dumps(key, ensure_ascii=False)}" for number, key in enumerate(store.keys(), 1))
        return "\n".join(lines) or "(empty array)"

    if command == "EXPIRE":
        if len(arguments) != 2 or len(arguments[1].split()) != 1:
            return _wrong_arguments(entered)
        seconds = _parse_integer(arguments[1])
        if seconds is None:
            return INTEGER_ERROR
        return f"(integer) {int(store.expire(arguments[0], seconds, now))}"

    if command == "CONFIG":
        return _config_reply(store, entered, arguments)

    if command == "INFO":
        if len(arguments) != 1 or arguments[0].lower() != "memory":
            return _wrong_arguments(entered)
        return f"used_memory:{store.used_memory}\nmaxmemory:{store.maxmemory}\nevicted_keys:{store.evicted_keys}"

    if command == "EXIT" or command == "QUIT":
        return _wrong_arguments(entered)
    return f"(error) ERR unknown command '{entered}'"


def main() -> None:
    """Read commands until exit, quit, or the input stream ends."""
    store = MemoryStore()
    while True:
        try:
            words = input(PROMPT).strip().split(maxsplit=2)
        except (EOFError, KeyboardInterrupt):
            return
        if not words:
            continue
        entered = words[0]
        command = entered.upper()
        if len(words) == 1 and (command == "EXIT" or command == "QUIT"):
            store.begin_command()
            return
        print(_reply(store, entered, words[1:]))


if __name__ == "__main__":
    main()
