"""Stable patient linkage without storing source IDs in the clinical tables."""

import hmac
import os
import secrets
from pathlib import Path


class LinkageError(Exception):
    """Key errors safe to report without revealing the key or its location."""


class PatientPseudonymizer:
    def __init__(self, key_path: Path, *, allow_create: bool):
        # Never silently assign new pseudonyms when rebuilding an existing store.
        if allow_create:
            try:
                fd = os.open(key_path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
            except FileExistsError:
                pass
            else:
                with os.fdopen(fd, "wb") as stream:
                    stream.write(secrets.token_bytes(32))
        try:
            self._key = key_path.read_bytes()
        except FileNotFoundError:
            raise LinkageError("Missing private linkage key. Restore it before rebuilding.") from None
        if len(self._key) != 32:
            raise LinkageError("Invalid private linkage key. Restore it before rebuilding.")

    def linkage_tag(self) -> bytes:
        # The prefix cannot occur in a UTF-8 patient identifier.
        return hmac.digest(self._key, b"\xfflinkage-v1", "sha256")

    def patient_key(self, source_id: str) -> str:
        source_id = source_id.strip()
        if not source_id:
            raise ValueError("A patient ID is required.")
        return hmac.digest(self._key, source_id.encode("utf-8"), "sha256").hex()
