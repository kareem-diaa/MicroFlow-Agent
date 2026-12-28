"""Optional archive of the original uploads, encrypted before they leave the process.

  MICROFLOW_ARCHIVE=off     default: originals are parsed and forgotten
  MICROFLOW_ARCHIVE=local   encrypted files in ./archive
  MICROFLOW_ARCHIVE=obs     encrypted objects in Huawei Cloud OBS (needs `pip install esdk-obs-python`)

The OBS path has not been run against a live account yet.
"""
from __future__ import annotations

import os
import secrets
from pathlib import Path

from cryptography.hazmat.primitives.ciphers.aead import AESGCM


class LocalStore:
    def __init__(self, root: Path):
        self.root = root

    def put(self, name: str, data: bytes) -> None:
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)


class ObsStore:
    def __init__(self, client, bucket: str):
        self.client, self.bucket = client, bucket

    @classmethod
    def from_env(cls) -> ObsStore:
        from obs import ObsClient
        client = ObsClient(access_key_id=os.environ["HUAWEICLOUD_SDK_AK"], secret_access_key=os.environ["HUAWEICLOUD_SDK_SK"],
                           server=os.environ["OBS_ENDPOINT"])
        return cls(client, os.environ["OBS_BUCKET"])

    def put(self, name: str, data: bytes) -> None:
        response = self.client.putContent(self.bucket, name, content=data)
        if response.status >= 300:
            raise RuntimeError(f"OBS refused the upload (HTTP {response.status})")


def seal(data: bytes, key: bytes, name: str) -> bytes:
    nonce = secrets.token_bytes(12)
    return nonce + AESGCM(key).encrypt(nonce, data, name.encode())


def unseal(blob: bytes, key: bytes, name: str) -> bytes:
    return AESGCM(key).decrypt(blob[:12], blob[12:], name.encode())


def store_from_env(base: Path):
    mode = os.getenv("MICROFLOW_ARCHIVE", "off").lower()
    return ObsStore.from_env() if mode == "obs" else LocalStore(base / "archive") if mode == "local" else None


def archive(store, key: bytes, business_id: int, digest: str, data: bytes) -> str | None:
    """Store the original under its own hash. Returns the object name, or None when archiving is off."""
    if store is None:
        return None
    name = f"business-{business_id}/{digest}.bin"
    store.put(name, seal(data, key, name))
    return name
