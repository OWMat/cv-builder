"""A small page for your phone: talk or type, and it lands in the inbox on your computer.

It runs apart from the studio, and only after you turn it on. A phone on the same Wi-Fi can add
notes with the secret link, but can't read anything: not the CV, and not the knowledge base.
"""

import io
import secrets
import socket
import threading
from pathlib import Path

import segno
import uvicorn
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from starlette.concurrency import run_in_threadpool

from cvbuilder.serving import ASSETS, read_upload
from cvbuilder.studio import Studio

NETWORK = "0.0.0.0"  # every device on the network of this computer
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


class PhonePage:
    """Turns the page for the phone on and off."""

    def __init__(self, studio: Studio, personal: Path, port: int) -> None:
        self.studio = studio
        self.personal = personal
        self.port = port
        self.server: uvicorn.Server | None = None
        self.thread: threading.Thread | None = None

    def start(self) -> None:
        """Make the page available on the home network."""
        if self.server:
            return
        key, address = phone_key(self.personal), local_address()
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        try:
            listener.bind((NETWORK, self.port))
            listener.listen()  # now a phone can already wait while the page starts
        except OSError as error:
            listener.close()
            raise ValueError(
                f"another program uses port {self.port}, which the phone needs"
            ) from error
        self.server = uvicorn.Server(
            uvicorn.Config(create_phone_app(self.studio, key), log_level="warning")
        )
        self.thread = threading.Thread(
            target=self.server.run, kwargs={"sockets": [listener]}, daemon=True
        )
        self.thread.start()
        self.studio.phone_link = f"http://{address}:{self.port}/?key={key}"

    def stop(self) -> None:
        """Close the page. The link stays the same for the next time."""
        if self.server and self.thread:
            self.server.should_exit = True
            self.thread.join(timeout=5)
        self.server = self.thread = None
        self.studio.phone_link = ""

    def qr_code(self) -> bytes:
        """The link as a picture that the camera of a phone can read."""
        if not self.studio.phone_link:
            raise ValueError("the page for your phone is off")
        picture = io.BytesIO()
        code = segno.make(self.studio.phone_link, micro=False)
        code.save(picture, kind="svg", scale=5, border=4, light="#ffffff")
        return picture.getvalue()
