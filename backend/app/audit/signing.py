"""F8: signed approvals. HMAC-SHA256 over the record hash and the previous hash.

The secret comes from CODESENTRY_SIGNING_KEY (or AUDIT_SIGNING_KEY) in backend/.env.
If it is not set, a random key is created once and kept in backend/.audit_signing_key
(that file is in .gitignore), so signatures still verify after a restart.

Honest limit: this is a shared secret. It proves a record was made by a program that
holds the key, not by one particular person.
"""
import hashlib
import hmac
import os
import secrets
from pathlib import Path

from dotenv import load_dotenv

BACKEND = Path(__file__).resolve().parents[2]
load_dotenv(BACKEND / ".env")
KEY_FILE = BACKEND / ".audit_signing_key"


def _key() -> bytes:
    env = (os.getenv("CODESENTRY_SIGNING_KEY") or os.getenv("AUDIT_SIGNING_KEY") or "").strip()
    if env:
        return env.encode("utf-8")
    if KEY_FILE.exists():
        stored = KEY_FILE.read_text(encoding="utf-8").strip()
        if stored:
            return stored.encode("utf-8")
    key = secrets.token_hex(32)
    KEY_FILE.write_text(key, encoding="utf-8")
    print("[audit] CODESENTRY_SIGNING_KEY is not set: created backend/.audit_signing_key")
    return key.encode("utf-8")


def sign(record_hash: str, prev_hash: str | None) -> str:
    """Signing the prev_hash as well means nobody can rewrite a link without the key."""
    message = f"{record_hash}:{prev_hash or ''}".encode("utf-8")
    return hmac.new(_key(), message, hashlib.sha256).hexdigest()


def verify(record_hash: str, prev_hash: str | None, signature: str | None) -> bool:
    if not signature:
        return False
    return hmac.compare_digest(sign(record_hash, prev_hash), signature)