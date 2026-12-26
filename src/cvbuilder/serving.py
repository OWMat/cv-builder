"""What the studio and the page for the phone share."""

import hashlib
from pathlib import Path
from typing import Any

from fastapi import Request
from fastapi.responses import Response
from fastapi.staticfiles import StaticFiles

CODE = Path(__file__).parent
ASSETS = CODE / "assets"
PAGE_FILES = {".html": "text/html", ".css": "text/css", ".js": "text/javascript"}
MAX_UPLOAD = 20_000_000  # bytes


def build_id() -> str:
    """A short name for the code as it is on the disk now. Another version has another name."""
    seen = hashlib.sha256()
    for path in sorted(CODE.rglob("*")):
        if path.suffix in (".py", ".typ", *PAGE_FILES):
            seen.update(path.relative_to(CODE).as_posix().encode() + path.read_bytes())
    return seen.hexdigest()[:12]


class PageFiles(StaticFiles):
    """The files of the page, as they were when the app started.

    After an update the running app still has the old Python code. A new page would ask it for
    things that it does not know, so it keeps the page that belongs to it.
    """

    def __init__(self) -> None:
        super().__init__(directory=ASSETS)
        files = [path for path in ASSETS.rglob("*") if path.suffix in PAGE_FILES]
        self.kept = {path.relative_to(ASSETS).as_posix(): path.read_bytes() for path in files}

    def page(self, name: str) -> Response:
        """One of the files that were kept."""
        return Response(self.kept[name], media_type=PAGE_FILES[Path(name).suffix])

    async def get_response(self, path: str, scope: Any) -> Response:
        """A file that was kept, or else a font or picture from the disk."""
        name = Path(path).as_posix()
        return self.page(name) if name in self.kept else await super().get_response(path, scope)


async def read_upload(request: Request, limit: int = MAX_UPLOAD) -> bytes:
    """The content of an uploaded file, up to a sensible size."""
    content = b""
    async for part in request.stream():
        content += part
        if len(content) > limit:
            raise ValueError(f"this file is larger than {limit // 1_000_000} MB")
    return content
