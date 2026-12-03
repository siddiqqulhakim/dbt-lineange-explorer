"""Tiny disk cache so re-opening the same project is instant."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

CACHE_DIR = Path(__file__).resolve().parent.parent / ".cache"

# Bump when the parser output changes so old cached graphs are not reused.
PARSER_VERSION = "3"


def _key(parts: list[bytes]) -> str:
    digest = hashlib.sha256()
    digest.update(PARSER_VERSION.encode())
    for part in parts:
        digest.update(len(part).to_bytes(8, "big"))
        digest.update(part)
    return digest.hexdigest()


def get(parts: list[bytes]) -> dict[str, Any] | None:
    path = CACHE_DIR / f"{_key(parts)}.json"
    if not path.exists():
        return None
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return None


def put(parts: list[bytes], payload: dict[str, Any]) -> None:
    try:
        CACHE_DIR.mkdir(parents=True, exist_ok=True)
        path = CACHE_DIR / f"{_key(parts)}.json"
        path.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    except OSError:
        pass
