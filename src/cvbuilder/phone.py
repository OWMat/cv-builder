"""A small page for your phone: talk or type, and it lands in the inbox on your computer.

It runs apart from the studio, and only when asked for. A phone on the same Wi-Fi can add notes with
the secret link, but can't read anything: not the CV, and not the knowledge base.
"""

import secrets
import socket
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from cvbuilder.studio import Studio
from cvbuilder.web import ASSETS, read_upload

LETTERS = "abcdefghjkmnpqrstuvwxyz23456789"  # without letters that look alike


def phone_key(personal: Path) -> str:
    """The secret in the link. It stays the same, so the page can be saved on the home screen."""
    path = personal / "phone-key.txt"
    if not path.exists():
        path.write_text("".join(secrets.choice(LETTERS) for _ in range(12)), encoding="utf-8")
    return path.read_text(encoding="utf-8").strip()


def local_address() -> str:
    """The address of this computer on the home network. This sends nothing."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as probe:
        try:
            probe.connect(("192.0.2.1", 9))
        except OSError as error:
            raise ValueError("this computer is not connected to a network") from error
        return probe.getsockname()[0]


def create_phone_app(studio: Studio, key: str) -> FastAPI:
    """The app that the phone sees."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)

    @app.middleware("http")
    async def only_with_the_link(request: Request, call_next) -> Response:
        if not secrets.compare_digest(request.query_params.get("key", "").encode(), key.encode()):
            return Response("Open the full link that the studio shows.", status_code=403)
        return await call_next(request)

    @app.exception_handler(ValueError)
    async def show_problem(request: Request, error: ValueError) -> JSONResponse:
        return JSONResponse({"error": str(error)}, status_code=400)

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(ASSETS / "phone.html")

    @app.post("/note")
    async def note(request: Request) -> dict[str, bool]:
        text = (await read_upload(request)).decode("utf-8", errors="replace")
        await run_in_threadpool(studio.inbox.add, text, "phone")
        return {"saved": True}

    @app.post("/file")
    async def file(request: Request, name: str) -> dict[str, bool]:
        content = await read_upload(request)
        await run_in_threadpool(studio.career.add_file, name, content)
        return {"saved": True}

    return app
