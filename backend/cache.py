"""Small cache facade: Redis when REDIS_URL is set, otherwise an in-process TTL dict.

Analysis results contain decrypted financial values. The in-memory default never leaves the process. Values that
go to Redis are sealed with AES-256-GCM first: Redis only ever holds ciphertext, and a value that was changed in
Redis fails authentication. Values are stored as JSON, so reading one can never run code.
"""
from __future__ import annotations

import hashlib
import hmac
import json
import secrets
import threading
import time
from datetime import date, datetime

from cryptography.exceptions import InvalidTag
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

from .config import MASTER_KEY, REDIS_URL

TTL_SECONDS = 300
_CACHE_KEY = hmac.new(MASTER_KEY, b"microflow-cache-v2", hashlib.sha256).digest()


def _encode(value: object) -> object:
    """JSON for the few types that an analysis holds besides the basic ones."""
    if isinstance(value, datetime):
        return {"$datetime": value.isoformat()}
    if isinstance(value, date):
        return {"$date": value.isoformat()}
    if hasattr(value, "item"):  # numpy numbers
        return value.item()
    raise TypeError(f"Cannot cache a {type(value).__name__}")


def _decode(obj: dict) -> object:
    if len(obj) == 1:
        if "$date" in obj:
            return date.fromisoformat(obj["$date"])
        if "$datetime" in obj:
            return datetime.fromisoformat(obj["$datetime"])
    return obj


def seal(name: str, value: object) -> bytes:
    nonce = secrets.token_bytes(12)
    return nonce + AESGCM(_CACHE_KEY).encrypt(nonce, json.dumps(value, default=_encode).encode(), name.encode())


def unseal(name: str, blob: bytes) -> object:
    return json.loads(AESGCM(_CACHE_KEY).decrypt(blob[:12], blob[12:], name.encode()), object_hook=_decode)


class _MemoryCache:
    def __init__(self) -> None:
        self._data: dict[str, tuple[float, object]] = {}
        self._lock = threading.Lock()

    def get(self, key: str):
        with self._lock:
            item = self._data.get(key)
            if not item:
                return None
            expires, value = item
            if expires < time.time():
                self._data.pop(key, None)
                return None
            return value

    def set(self, key: str, value: object, ttl: int = TTL_SECONDS) -> None:
        with self._lock:
            self._data[key] = (time.time() + ttl, value)

    def delete(self, key: str) -> None:
        with self._lock:
            self._data.pop(key, None)


class _RedisCache:
    def __init__(self, client) -> None:
        self._r = client

    def get(self, key: str):
        raw = self._r.get(key)
        try:
            return unseal(key, raw) if raw else None
        except InvalidTag:
            self._r.delete(key)
            return None

    def set(self, key: str, value: object, ttl: int = TTL_SECONDS) -> None:
        self._r.setex(key, ttl, seal(key, value))

    def delete(self, key: str) -> None:
        self._r.delete(key)


def _build():
    if REDIS_URL:
        try:
            import redis  # imported lazily so Redis stays optional

            c = _RedisCache(redis.Redis.from_url(REDIS_URL))
            c._r.ping()
            return c
        except Exception:  # noqa: BLE001 - fall back to memory if Redis is unreachable
            pass
    return _MemoryCache()


cache = _build()
