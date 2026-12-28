"""Egyptian data connectors and the Huawei Cloud adapters (with stand-ins for the cloud SDKs)."""
import json
import os
import types
from datetime import date
from pathlib import Path

import pytest

from backend.cache import _RedisCache
from backend.cloud.keys import cloud_master_key
from backend.cloud.storage import ObsStore, archive, unseal
from backend.connectors import REGISTRY, detect
from backend.connectors.eta import terms_days
from backend.connectors.paymob import signature
from backend.parser import ParseError

SAMPLES = Path(__file__).resolve().parent.parent / "data" / "samples" / "connectors"


@pytest.mark.parametrize("name, connector, count", [
    ("eta_einvoices.json", "eta_einvoice", 3), ("paymob_transactions.json", "paymob", 3), ("ledger_arabic.csv", "excel_ledger", 3),
    ("bank_messages.txt", "bank_messages", 4), ("whatsapp_chat.txt", "whatsapp_export", 2),
])
def test_each_sample_is_detected_and_parsed(name, connector, count):
    data = (SAMPLES / name).read_bytes()
    found = detect(name, data)
    assert found.id == connector and len(found.parse(name, data).records) == count


@pytest.mark.parametrize("text, days", [("Net 45", 45), ("30 days", 30), ("السداد خلال ٦٠ يوم", 60), ("cash on delivery", 0), ("", None), (None, None)])
def test_payment_terms(text, days):
    assert terms_days(text) == days


def test_eta_missing_terms_are_reported_and_foreign_invoices_skipped():
    data = (SAMPLES / "eta_einvoices.json").read_bytes()
    r = REGISTRY["eta_einvoice"].parse("e.json", data, "512-884-301")
    assert any("no payment terms" in w for w in r.warnings) and r.records[1]["due_date"] == date(2026, 11, 22)
    with pytest.raises(ParseError):
        REGISTRY["eta_einvoice"].parse("e.json", data, "999-999-999")


def test_paymob_signature_is_enforced(monkeypatch):
    monkeypatch.setenv("PAYMOB_HMAC_SECRET", "demo-secret-not-real")
    data = (SAMPLES / "paymob_transactions.json").read_bytes()
    assert len(REGISTRY["paymob"].parse("p.json", data).records) == 3
    events = json.loads(data)
    events[0]["obj"]["amount_cents"] *= 10
    with pytest.raises(ParseError, match="signature"):
        REGISTRY["paymob"].parse("p.json", json.dumps(events).encode())


def test_paymob_signature_field_order():
    obj = {"amount_cents": 100, "success": True, "order": {"id": 5}, "source_data": {"type": "card"}}
    import hashlib
    import hmac
    assert signature(obj, "s") == hmac.new(b"s", b"1005cardtrue", hashlib.sha512).hexdigest()


def test_import_through_the_api_counts_money_once(client, owner, loaded):
    statement = next(f for f in client.get("/api/connectors", headers=owner).json() if f["id"] == "paymob")
    assert statement["basis"].startswith("Published")
    data = (SAMPLES / "eta_einvoices.json").read_bytes()
    r = client.post("/api/connectors/import", headers=owner, files={"file": ("eta.json", data)}).json()
    assert r["connector"] == "eta_einvoice" and r["invoices_added"] == 3
    text = (SAMPLES / "bank_messages.txt").read_bytes()
    assert client.post("/api/connectors/import", headers=owner, files={"file": ("sms.txt", text)}).json()["transactions_added"] == 4
    again = client.post("/api/connectors/import", headers=owner, files={"file": ("sms2.txt", text + b"\n")}).json()
    assert again["transactions_added"] == 0 and "not counted twice" in again["warnings"][-1]
    assert client.post("/api/connectors/import", headers=owner, files={"file": ("x.bin", b"\x00\x01")}).status_code == 422


def test_master_key_from_kms_is_decrypted_once(monkeypatch):
    key, calls = os.urandom(32), []
    monkeypatch.setenv("MICROFLOW_MASTER_KEY_CIPHERTEXT", "cipher")
    assert cloud_master_key(lambda c, region: calls.append((c, region)) or key) == key and calls == [("cipher", "af-north-1")]
    with pytest.raises(RuntimeError):
        cloud_master_key(lambda *_: b"short")
    monkeypatch.delenv("MICROFLOW_MASTER_KEY_CIPHERTEXT")
    assert cloud_master_key() is None


def test_obs_archive_holds_only_ciphertext():
    stored, key = {}, os.urandom(32)
    client = types.SimpleNamespace(putContent=lambda bucket, name, content: stored.update({(bucket, name): content}) or types.SimpleNamespace(status=200))
    name = archive(ObsStore(client, "mf"), key, 1, "abc", b"secret statement")
    blob = stored[("mf", name)]
    assert b"secret" not in blob and unseal(blob, key, name) == b"secret statement"


def test_redis_values_are_encrypted_and_authenticated():
    class FakeRedis(dict):
        def setex(self, k, ttl, v):
            self[k] = v

        def delete(self, k):
            self.pop(k, None)
    store = FakeRedis()
    cache = _RedisCache(store)
    cache.set("a", {"buyer": "Nile View Hotel"})
    assert b"Nile" not in store["a"] and cache.get("a") == {"buyer": "Nile View Hotel"}
    store["a"] = store["a"][:-1] + bytes([store["a"][-1] ^ 1])
    assert cache.get("a") is None and "a" not in store


