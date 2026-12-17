"""Post progress updates (text, images, GIFs, videos) to a Discord webhook.

Optional. The webhook URL is read from the DISCORD_WEBHOOK_URL environment variable or the repo's
.env file (git-ignored); without one, notify() does nothing. Discord limits: 2000 chars per message, ~10 MB per upload without boost.
"""
from __future__ import annotations

import json
import mimetypes
import os
import urllib.request
import uuid
from pathlib import Path

_REPO_ROOT = Path(__file__).resolve().parents[2]
_MAX_CONTENT = 2000


def _webhook_url() -> str | None:
    url = os.environ.get("DISCORD_WEBHOOK_URL")
    env = _REPO_ROOT / ".env"
    if not url and env.exists():
        for line in env.read_text().splitlines():
            key, _, value = line.partition("=")
            if key.strip() == "DISCORD_WEBHOOK_URL":
                url = value.strip()
    return url or None


def _chunks(text: str) -> list[str]:
    """Split on line boundaries so each message fits Discord's limit."""
    out, cur = [], ""
    for line in text.splitlines(keepends=True):
        while len(line) > _MAX_CONTENT:
            out.append(line[:_MAX_CONTENT])
            line = line[_MAX_CONTENT:]
        if len(cur) + len(line) > _MAX_CONTENT:
            out.append(cur)
            cur = ""
        cur += line
    if cur:
        out.append(cur)
    return out or [""]


def _post(payload: dict, files: list[Path]) -> None:
    boundary = uuid.uuid4().hex
    body = bytearray()

    def part(headers: str, data: bytes) -> None:
        body.extend(f"--{boundary}\r\n{headers}\r\n\r\n".encode())
        body.extend(data)
        body.extend(b"\r\n")

    part('Content-Disposition: form-data; name="payload_json"\r\nContent-Type: application/json',
         json.dumps(payload).encode())
    for i, f in enumerate(files):
        ctype = mimetypes.guess_type(f.name)[0] or "application/octet-stream"
        part(f'Content-Disposition: form-data; name="files[{i}]"; filename="{f.name}"\r\nContent-Type: {ctype}',
             f.read_bytes())
    body.extend(f"--{boundary}--\r\n".encode())

    req = urllib.request.Request(
        _webhook_url(), data=bytes(body), method="POST",
        headers={"Content-Type": f"multipart/form-data; boundary={boundary}", "User-Agent": "SekiroGym (notify, 1.0)"},
    )
    with urllib.request.urlopen(req, timeout=15) as resp:
        resp.read()


def notify(text: str = "", files: list[str | Path] | None = None) -> bool:
    """Send text (split across messages if long) and up to 10 attachments with the last message.

    Returns False without sending when no webhook is configured.
    """
    if not _webhook_url():
        return False
    paths = [Path(f) for f in files or []]
    parts = _chunks(text)
    for i, chunk in enumerate(parts):
        last = i == len(parts) - 1
        _post({"content": chunk}, paths[:10] if last else [])
    return True
