"""The web server of the studio, which only this computer can reach."""

from typing import Annotated, Any
from urllib.parse import quote

from fastapi import Body, FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse, PlainTextResponse, Response
from pydantic import BaseModel
from starlette.concurrency import run_in_threadpool

from cvbuilder import backup
from cvbuilder.phone import PhonePage
from cvbuilder.serving import PageFiles, build_id, read_upload
from cvbuilder.studio import Studio

MAX_BACKUP = 200_000_000  # bytes
WORD = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
Text = Annotated[str, Body()]
Number = Annotated[int, Body()]


class DesignChoices(BaseModel):
    """The choices that change; the others stay as they are."""

    template: str | None = None
    color: str | None = None
    font: str | None = None
    photo: bool | None = None


def create_app(studio: Studio, port: int) -> FastAPI:
    """The app for one studio."""
    app = FastAPI(docs_url=None, redoc_url=None, openapi_url=None)
    files, build = PageFiles(), build_id()
    app.mount("/assets", files)
    app.state.stop = lambda: None  # what ends the program; `cv studio` sets it
    phone = app.state.phone = PhonePage(studio, studio.personal, port + 1)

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
    def page() -> Response:
        return files.page("studio.html")

    @app.get("/api/build")
    def which_build() -> dict[str, str]:
        return {"build": build}

    @app.post("/api/stop")
    def stop() -> dict[str, bool]:
        phone.stop()
        app.state.stop()
        return {"stopping": True}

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

    @app.get("/cv.docx")
    def word() -> Response:
        name = f"{studio.owner() or 'My'} - CV.docx"
        headers = {"Content-Disposition": f"attachment; filename*=UTF-8''{quote(name)}"}
        return Response(studio.word(), media_type=WORD, headers=headers)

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

    @app.post("/api/improve/ask")
    def ask_first() -> dict[str, Any]:
        studio.improve.ask()
        return studio.state()

    @app.post("/api/improve/propose")
    def propose() -> dict[str, Any]:
        studio.improve.propose()
        return studio.state()

    @app.post("/api/improve/look")
    def look_at_the_result() -> dict[str, Any]:
        studio.improve.look()
        return studio.state()

    @app.post("/api/rejected/why")
    def explain_rejected(idea: Text, why: Text) -> dict[str, Any]:
        with studio.lock:
            studio.rejected.explain(studio.cv_path, idea, why)
        return studio.state()

    @app.post("/api/rejected/allow")
    def allow_again(idea: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        with studio.lock:
            studio.rejected.allow(studio.cv_path, idea)
        return studio.state()

    @app.post("/api/stranger")
    def look_as_a_stranger() -> dict[str, Any]:
        studio.whole.look()
        return studio.state()

    @app.post("/api/plan")
    def rework(aim: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.whole.rework(aim)
        return studio.state()

    @app.post("/api/plan/use")
    def use_plan(proposals: Annotated[list[str], Body(embed=True)]) -> dict[str, Any]:
        studio.whole.use(proposals)
        return studio.state()

    @app.post("/api/plan/skip")
    def skip_plan(item: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        skipped = studio.whole.skip(item)
        return studio.state() | {"skipped": skipped}

    @app.post("/api/job/rewrite")
    def rewrite_job(start: Number, old: Text) -> dict[str, Any]:
        studio.jobs.rewrite(start, old)
        return studio.state()

    @app.post("/api/job/use")
    def use_proposals(heading: Text, proposals: Annotated[list[str], Body()]) -> dict[str, Any]:
        studio.jobs.use(heading, proposals)
        return studio.state()

    @app.post("/api/job/skip")
    def skip_proposal(heading: Text, item: Text) -> dict[str, Any]:
        skipped = studio.jobs.skip(heading, item)
        return studio.state() | {"skipped": skipped}

    @app.post("/api/job/answer")
    def answer_question(heading: Text, question: Text, answer: Text) -> dict[str, Any]:
        note = studio.jobs.answer(heading, question, answer)
        return studio.state() | {"added": note.id}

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
        skipped = studio.skip_addition(addition)
        return studio.state() | {"skipped": skipped}

    @app.post("/api/letter/write")
    def write_letter(ask: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.write_letter(ask)
        return studio.state()

    @app.post("/api/letter")
    def save_letter(text: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.save_letter(text)
        return studio.state()

    @app.post("/api/interview/prepare")
    def prepare() -> dict[str, Any]:
        studio.prepare()
        return studio.state()

    @app.post("/api/interview/practise")
    def practise(question: Text, answer: Text) -> dict[str, Any]:
        studio.practise(question, answer)
        return studio.state()

    @app.post("/api/update/use")
    def use_update(update: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.versions.use_update(update)
        return studio.state()

    @app.post("/api/update/use-all")
    def use_all_updates() -> dict[str, Any]:
        studio.versions.use_all_updates()
        return studio.state()

    @app.post("/api/update/skip")
    def skip_update(update: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.versions.skip_update(update)
        return studio.state()

    @app.post("/api/translate")
    def translate() -> dict[str, Any]:
        studio.versions.translate()
        return studio.state()

    @app.post("/api/translate/changes")
    def translate_changes() -> dict[str, Any]:
        studio.versions.translate_changes()
        return studio.state()

    @app.post("/api/difference/use")
    def use_difference(difference: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.versions.use_difference(difference)
        return studio.state()

    @app.post("/api/difference/keep")
    def keep_difference(difference: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        studio.versions.keep_difference(difference)
        return studio.state()

    @app.post("/api/phone")
    def turn_phone(on: Annotated[bool, Body(embed=True)]) -> dict[str, Any]:
        if on:
            phone.start()
        else:
            phone.stop()
        return studio.state()

    @app.get("/phone.svg")
    def qr_code() -> Response:
        return Response(phone.qr_code(), media_type="image/svg+xml")

    @app.post("/api/backup")
    def make_backup() -> Response:
        content = studio.back_up()
        headers = {"X-File-Name": backup.file_name()}
        return Response(content, media_type="application/zip", headers=headers)

    @app.post("/api/backup/restore")
    async def restore_backup(request: Request) -> dict[str, Any]:
        content = await read_upload(request, MAX_BACKUP)
        await run_in_threadpool(studio.restore, content)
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
    def add_vacancy(title: Text, text: Text, version: Text = "") -> dict[str, Any]:
        studio.add_vacancy(title, text, version)
        return studio.state()

    @app.post("/api/vacancy/status")
    def set_status(vacancy: Text, status: Text) -> dict[str, Any]:
        studio.set_status(vacancy, status)
        return studio.state()

    @app.post("/api/vacancy/next")
    def set_next(vacancy: Text, text: Text, date: Text) -> dict[str, Any]:
        studio.vacancies.set_next(vacancy, text, date)
        return studio.state()

    @app.get("/sent/{vacancy}/{kind}.pdf")
    def sent(vacancy: str, kind: str) -> Response:
        path = studio.vacancies.sent_path(studio.vacancies.cv_path(vacancy), kind)
        if not path.exists():
            return Response("There is no copy of this.", status_code=404)
        return FileResponse(path, media_type="application/pdf")

    @app.post("/api/vacancy/delete")
    def remove_vacancy(vacancy: Annotated[str, Body(embed=True)]) -> dict[str, Any]:
        deleted = studio.remove_vacancy(vacancy)
        return studio.state() | {"deleted": deleted}

    @app.post("/api/vacancy/restore")
    def restore_vacancy(deleted: Text, vacancy: Text) -> dict[str, Any]:
        studio.vacancies.restore(deleted, vacancy)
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
        deleted = studio.knowledge.delete(card)
        return studio.career.state() | {"deleted": deleted}

    @app.post("/api/card/restore")
    def restore_card(deleted: Text, card: Text) -> dict[str, Any]:
        studio.knowledge.restore(deleted, card)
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
