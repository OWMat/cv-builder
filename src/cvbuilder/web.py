"""The web server of the studio, which only this computer can reach."""

import mimetypes
from pathlib import Path
from typing import Annotated, Any

from fastapi import Body, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from cvbuilder.studio import Studio

# Some Windows computers call this plain text, and then the browser refuses to run the scripts.
mimetypes.add_type("text/javascript", ".js")
ASSETS = Path(__file__).parent / "assets"
MAX_UPLOAD = 20_000_000  # bytes
Text = Annotated[str, Body()]
Number = Annotated[int, Body()]


class DesignChoices(BaseModel):
    """The choices that change; the others stay as they are."""

    template: str | None = None
    color: str | None = None
    font: str | None = None
    photo: bool | None = None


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

    @app.get("/cv.txt")
    def plain_text() -> PlainTextResponse:
        return PlainTextResponse(studio.plain_text())

    @app.get("/letter.pdf")
    def letter_pdf() -> Response:
        path = studio.letter_path
        if path is None or not path.exists():
            return Response("There is no letter yet.", status_code=404)
        return FileResponse(path, filename=path.name, content_disposition_type="inline")

    @app.get("/letter/{number}.png")
    def letter_image(number: int) -> Response:
        if studio.letter is None or not 0 <= number < len(studio.letter.pages):
            return Response(status_code=404)
        return Response(studio.letter.pages[number], media_type="image/png")

    @app.get("/template/{name}.png")
    def template(name: str) -> Response:
        return Response(studio.thumbnail(name), media_type="image/png")

    @app.get("/photo.jpg")
    def photo() -> Response:
        if not studio.photo_path.exists():
            return Response(status_code=404)
        return FileResponse(studio.photo_path)

    @app.post("/api/photo")
    async def set_photo(request: Request) -> dict[str, Any]:
        content = await read_upload(request)
        await run_in_threadpool(studio.set_photo, content)
        return studio.state()

    @app.post("/api/photo/delete")
    def remove_photo() -> dict[str, Any]:
        studio.remove_photo()
        return studio.state()

    @app.post("/api/design")
    def redesign(choices: DesignChoices) -> dict[str, Any]:
        studio.redesign(**choices.model_dump(exclude_none=True))
        return studio.state()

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

    @app.post("/api/addition/use")
    def use_addition(addition: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.use_addition(addition)
        return studio.state()

    @app.post("/api/addition/skip")
    def skip_addition(addition: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.skip_addition(addition)
        return studio.state()

    @app.post("/api/letter/write")
    def write_letter(ask: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.write_letter(ask)
        return studio.state()

    @app.post("/api/letter")
    def save_letter(text: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.save_letter(text)
        return studio.state()

    @app.post("/api/import")
    async def import_cv(request: Request, file: str, name: str) -> dict[str, Any]:
        content = await read_upload(request)
        note = await run_in_threadpool(studio.import_cv, name, file, content)
        return studio.state() | {"added": note.id}

    @app.post("/api/open")
    def open_cv(vacancy: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.open(vacancy)
        return studio.state()

    @app.post("/api/vacancy")
    def add_vacancy(title: Text, text: Text) -> dict[str, Any]:
        studio.add_vacancy(title, text)
        return studio.state()

    @app.post("/api/vacancy/status")
    def set_status(vacancy: Text, status: Text) -> dict[str, Any]:
        studio.vacancies.set_status(vacancy, status)
        return studio.state()

    @app.post("/api/vacancy/delete")
    def remove_vacancy(vacancy: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.remove_vacancy(vacancy)
        return studio.state()

    @app.get("/api/knowledge")
    def knowledge() -> dict[str, Any]:
        return studio.career.state()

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
        return studio.career.state()

    @app.post("/api/card/delete")
    def delete_card(card: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.knowledge.delete(card)
        return studio.career.state()

    @app.post("/api/note")
    def add_note(text: Text, source: Text = "typed") -> dict[str, Any]:
        note = studio.inbox.add(text, source)
        return studio.career.state() | {"added": note.id}

    @app.post("/api/file")
    async def add_file(request: Request, name: str) -> dict[str, Any]:
        content = await read_upload(request)
        note = await run_in_threadpool(studio.career.add_file, name, content)
        return studio.career.state() | {"added": note.id}

    @app.post("/api/note/sort")
    def sort_note(note: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.career.sort_note(note, studio.owner())
        return studio.career.state()

    @app.post("/api/note/accept")
    def accept(
        note: Text, position: Number, title: Text, kind: Text, when: Text, body: Text
    ) -> dict[str, Any]:
        edited = {"title": title, "kind": kind, "when": when, "body": body}
        studio.career.accept(note, position, edited)
        return studio.career.state()

    @app.post("/api/note/accept-all")
    def accept_all(note: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.career.accept_all(note)
        return studio.career.state()

    @app.post("/api/note/skip")
    def skip(note: Text, position: Number) -> dict[str, Any]:
        studio.career.skip(note, position)
        return studio.career.state()

    @app.post("/api/note/finish")
    def finish(note: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.inbox.finish(note)
        return studio.career.state()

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
