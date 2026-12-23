"""The web server of the studio, which only this computer can reach."""

from pathlib import Path
from typing import Annotated, Any

from fastapi import Body, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, Response
from fastapi.staticfiles import StaticFiles

from cvbuilder.studio import Studio

ASSETS = Path(__file__).parent / "assets"
MAX_UPLOAD = 20_000_000  # bytes
Text = Annotated[str, Body()]
Number = Annotated[int, Body()]


async def read_upload(request: Request) -> bytes:
    """The content of an uploaded file, up to a sensible size."""
    content = b""
    async for part in request.stream():
        content += part
        if len(content) > MAX_UPLOAD:
            raise ValueError("this file is larger than 20 MB")
    return content


def create_app(studio: Studio, port: int) -> FastAPI:
    """The app for one studio."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    app.mount("/assets", StaticFiles(directory=ASSETS))

    @app.middleware("http")
    async def only_this_page(request: Request, call_next: Any) -> Response:
        """Other websites must not be able to read or change the CV through the browser.

        They can't send the extra header without asking permission first, which is never given.
        """
        local = request.headers.get("host") in (f"127.0.0.1:{port}", f"localhost:{port}")
        if not local or (request.method != "GET" and "x-cv-studio" not in request.headers):
            return Response("local use only", status_code=403)
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ValueError)
    async def show_problem(request: Request, error: ValueError) -> JSONResponse:
        return JSONResponse({"error": str(error)}, status_code=400)

    @app.get("/")
    def page() -> FileResponse:
        return FileResponse(ASSETS / "studio.html")

    @app.get("/page/{number}.png")
    def image(number: int) -> Response:
        if not 0 <= number < len(studio.pages):
            return Response(status_code=404)
        return Response(studio.pages[number], media_type="image/png")

    @app.get("/cv.pdf")
    def pdf() -> Response:
        if studio.pdf_path is None or not studio.pdf_path.exists():
            return Response("There is no PDF yet.", status_code=404)
        name = studio.pdf_path.name
        return FileResponse(studio.pdf_path, filename=name, content_disposition_type="inline")

    @app.get("/api/state")
    def state() -> dict[str, Any]:
        return studio.state()

    @app.post("/api/change")
    def change(start: Number, old: Text, new: Text, option: Text = "") -> dict[str, Any]:
        studio.change(start, old, new, option)
        return studio.state()

    @app.post("/api/add")
    def add(start: Number, old: Text, kind: Text, text: Text) -> dict[str, Any]:
        studio.add(start, old, kind, text)
        return studio.state()

    @app.post("/api/move")
    def move(start: Number, old: Text, step: Number) -> dict[str, Any]:
        studio.move(start, old, step)
        return studio.state()

    @app.post("/api/undo")
    def undo() -> dict[str, Any]:
        studio.undo()
        return studio.state()

    @app.post("/api/confirm")
    def confirm(start: Number, old: Text, remember: Annotated[bool, Body()]) -> dict[str, Any]:
        studio.confirm(start, old, remember)
        return studio.state()

    @app.post("/api/suggest")
    def suggest(start: Number, old: Text, ask: Text) -> dict[str, Any]:
        studio.suggest(start, old, ask)
        return studio.state()

    @app.post("/api/review")
    def review() -> dict[str, Any]:
        studio.review()
        return studio.state()

    @app.post("/api/open")
    def open_cv(vacancy: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.open(vacancy)
        return studio.state()

    @app.post("/api/vacancy")
    def add_vacancy(title: Text, text: Text) -> dict[str, Any]:
        studio.add_vacancy(title, text)
        return studio.state()

    @app.get("/api/knowledge")
    def knowledge() -> dict[str, Any]:
        return studio.knowledge_state()

    @app.post("/api/card")
    def save_card(
        title: Text,
        kind: Text,
        body: Text,
        when: Text = "",
        private: Annotated[bool, Body()] = False,
        card: Text = "",
    ) -> dict[str, Any]:
        studio.knowledge.save(title, kind, body, when, private, card)
        return studio.knowledge_state()

    @app.post("/api/card/delete")
    def delete_card(card: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.knowledge.delete(card)
        return studio.knowledge_state()

    @app.post("/api/note")
    def add_note(text: Text, source: Text = "typed") -> dict[str, Any]:
        note = studio.inbox.add(text, source)
        return studio.knowledge_state() | {"added": note.id}

    @app.post("/api/file")
    async def add_file(request: Request, name: str) -> dict[str, Any]:
        from starlette.concurrency import run_in_threadpool

        content = await read_upload(request)
        note = await run_in_threadpool(studio.add_file, name, content)
        return studio.knowledge_state() | {"added": note.id}

    @app.post("/api/note/sort")
    def sort_note(note: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.sort_note(note)
        return studio.knowledge_state()

    @app.post("/api/note/accept")
    def accept(
        note: Text, position: Number, title: Text, kind: Text, when: Text, body: Text
    ) -> dict[str, Any]:
        edited = {"title": title, "kind": kind, "when": when, "body": body}
        studio.accept(note, position, edited)
        return studio.knowledge_state()

    @app.post("/api/note/skip")
    def skip(note: Text, position: Number) -> dict[str, Any]:
        studio.skip(note, position)
        return studio.knowledge_state()

    @app.post("/api/note/finish")
    def finish(note: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.inbox.finish(note)
        return studio.knowledge_state()

    @app.get("/api/settings")
    def settings() -> dict[str, Any]:
        return studio.ai.settings()

    @app.post("/api/settings/key")
    def save_key(provider: Text, key: Text) -> dict[str, Any]:
        studio.ai.save_key(provider, key)
        return studio.ai.settings()

    @app.post("/api/settings/model")
    def choose_model(job: Text, model: Text) -> dict[str, Any]:
        studio.ai.choose(job, model)
        return studio.ai.settings()

    @app.post("/api/settings/limit")
    def set_limit(dollars: Annotated[float, Body(embed=True)]) -> dict[str, Any]:
        studio.ai.set_limit(dollars)
        return studio.ai.settings()

    @app.post("/api/interview")
    def interview() -> dict[str, Any]:
        return {"questions": studio.interview()}

    return app
