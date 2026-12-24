"""What the studio and the page for the phone share."""

from pathlib import Path

from fastapi import Request

ASSETS = Path(__file__).parent / "assets"
MAX_UPLOAD = 20_000_000  # bytes


async def read_upload(request: Request, limit: int = MAX_UPLOAD) -> bytes:
    """The content of an uploaded file, up to a sensible size."""
    content = b""
    async for part in request.stream():
        content += part
        if len(content) > limit:
            raise ValueError(f"this file is larger than {limit // 1_000_000} MB")
    return content
