"""Cryptographic hashing utilities for dataset integrity verification."""

from __future__ import annotations

import hashlib
from pathlib import Path

_CHUNK_SIZE = 65536


def compute_sha256(file_path: Path) -> str:
    """Compute the hex-encoded SHA-256 hash of a file without modifying it."""
    digest = hashlib.sha256()
    with file_path.open("rb") as handle:
        while chunk := handle.read(_CHUNK_SIZE):
            digest.update(chunk)
    return digest.hexdigest()
