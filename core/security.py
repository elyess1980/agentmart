"""Security helpers shared by the API and the admin scripts."""

import hashlib


def hash_api_key(raw_key: str) -> str:
    """Return the SHA-256 hex digest of an API key.

    Only the digest is stored. The raw key is never written to the database.
    """
    return hashlib.sha256(raw_key.encode("utf-8")).hexdigest()
