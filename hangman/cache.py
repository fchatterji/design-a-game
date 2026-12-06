"""In-process key/value cache that replaces App Engine memcache."""

_store: dict[str, str] = {}


def get_value(key: str) -> str | None:
    """Return the cached value for key, or None."""
    return _store.get(key)


def set_value(key: str, value: str) -> None:
    """Store value under key."""
    _store[key] = value


def clear() -> None:
    """Remove every cached value."""
    _store.clear()
