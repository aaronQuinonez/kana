"""API local y archivos estáticos de la aplicación."""

import argparse
import asyncio
from contextlib import asynccontextmanager, suppress
import logging
from pathlib import Path
from threading import Thread
from time import sleep
import webbrowser

from fastapi import FastAPI, HTTPException, Request
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field
from starlette.middleware.trustedhost import TrustedHostMiddleware
import uvicorn

from .clock import Clock, SystemClock
from .config import ROOT, Config, load_config
from .content import load_catalog
from .store import Store
from .study import SessionExpired, Study

HOST = "127.0.0.1"                                  # Dirección fija de loopback del equipo.
PORT = 8765                                        # Puerto local predeterminado.
STATIC = Path(__file__).resolve().parent / "static"  # Archivos que se envían al navegador.
PAGES = ("/", "/sesion", "/practica", "/progreso", "/ajustes", "/nivel", "/vocabulario", "/mis-palabras")


class SessionInput(BaseModel):
    kind: str = "kana"
    lessons: tuple[int, ...] = ()
    stuck: bool = False
    mode: str                 # Origen de las tarjetas para esta sesión.
    scripts: tuple[str, ...] = ()  # Silabarios marcados en la práctica libre.
    groups: tuple[str, ...] = ()   # Grupos marcados en la práctica libre.


class AnswerInput(BaseModel):
    token: str                 # Identificador de la pregunta que se está contestando.
    answer: str | None = Field(max_length=500)  # Respuesta o None para «No sé».


class NoteInput(BaseModel):
    note: str = ""


class WordInput(NoteInput):
    jp: str = ""
    reading: str
    es: str
    pos: str = ""


class PreferencesInput(BaseModel):
    new_per_day_vocab: int | None = Field(None, strict=True)
    stuck_threshold: int | None = Field(None, strict=True)
    new_per_day: int = Field(strict=True)   # Cupo diario que guardará SQLite.
    session_size: int = Field(strict=True)  # Tarjetas distintas por sesión.


class ResetInput(BaseModel):
    confirm: bool = Field(strict=True)  # El navegador lo envía tras la confirmación explícita.


def create_app(data_dir: Path = ROOT / "data", clock: Clock | None = None,
               config: Config | None = None) -> FastAPI:
    config = config or load_config()
    clock = clock or SystemClock()
    study = Study(load_catalog(), Store(data_dir / "progress.db", config), config, clock)

    async def automatic_backups():
        while True:
            await asyncio.sleep(config.backup_check_seconds)
            try:
                await asyncio.to_thread(study.backup)
            except OSError:
                logging.getLogger(__name__).exception("No se pudo guardar la copia automática.")

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            await asyncio.to_thread(study.backup)
        except OSError:
            logging.getLogger(__name__).exception("No se pudo guardar la copia automática.")
        backup_task = asyncio.create_task(automatic_backups())
        try:
            yield
        finally:
            backup_task.cancel()
            with suppress(asyncio.CancelledError):
                await backup_task

    app = FastAPI(title="Kana", lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)
    app.add_middleware(TrustedHostMiddleware, allowed_hosts=[HOST, "localhost"])

    @app.middleware("http")
    async def local_requests(request: Request, call_next):
        # Origen de un formulario o petición iniciada por el navegador.
        origin = request.headers.get("origin")
        if request.method not in ("GET", "HEAD", "OPTIONS") and origin:
            if origin != f"http://{request.headers.get('host')}":
                return JSONResponse(status_code=403, content={"detail": "Abre Kana desde su dirección local."})
        response = await call_next(request)
        response.headers["Content-Security-Policy"] = "default-src 'self'; frame-ancestors 'none'; base-uri 'none'"
        if request.url.path.startswith("/api/"):
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(ValueError)
    async def invalid_request(_request: Request, error: ValueError):
        return JSONResponse(status_code=400, content={"detail": str(error)})

    @app.exception_handler(SessionExpired)
    async def expired_request(_request: Request, error: SessionExpired):
        return JSONResponse(status_code=409, content={"detail": str(error)})

    def shell():
        return FileResponse(STATIC / "index.html")

    for path in PAGES:
        app.add_api_route(path, shell, methods=["GET"], include_in_schema=False)
    app.mount("/static", StaticFiles(directory=STATIC), name="static")

    @app.get("/api/home")
    def home():
        return study.home()

    @app.get("/api/vocabulary")
    def vocabulary(lesson: int | None = None):
        return study.vocabulary(lesson)

    @app.post("/api/vocabulary/visited")
    def visited():
        study.mark_visited()
        return {"ok": True}

    @app.post("/api/words")
    def add_word(body: WordInput):
        return study.save_word(None, body.model_dump(exclude={"note"}), body.note)

    @app.put("/api/words/{key}")
    def edit_word(key: str, body: WordInput):
        return study.save_word(key, body.model_dump(exclude={"note"}), body.note)

    @app.delete("/api/words/{key}")
    def delete_word(key: str):
        study.delete_word(key)
        return {"ok": True}

    @app.put("/api/notes/{key}")
    def note(key: str, body: NoteInput):
        return study.save_word(key, None, body.note)

    @app.get("/api/progress")
    def progress():
        return study.progress()

    @app.get("/api/settings")
    def preferences():
        return study.preferences()

    @app.put("/api/settings")
    def save_preferences(body: PreferencesInput):
        return study.update_preferences(**body.model_dump())

    @app.get("/api/export")
    def export_progress():
        return JSONResponse(
            study.store.export(),
            headers={"Content-Disposition": 'attachment; filename="kana-progreso.json"'},
        )

    @app.post("/api/import")
    def import_progress(body: dict):
        study.restore(body)
        return {"ok": True}

    @app.post("/api/reset")
    def reset_progress(body: ResetInput):
        if not body.confirm:
            raise HTTPException(400, "Confirma el reinicio del progreso.")
        study.reset()
        return {"ok": True}

    @app.post("/api/placement/skip")
    def skip_placement():
        study.skip_placement()
        return {"ok": True}

    @app.get("/api/sessions/current")
    def current_session():
        return study.current()

    @app.post("/api/sessions")
    def start_session(body: SessionInput):
        return study.start(**body.model_dump())

    @app.post("/api/sessions/{session_id}/present")
    def present(session_id: str):
        return study.present(session_id)

    @app.post("/api/sessions/{session_id}/answer")
    def answer(session_id: str, body: AnswerInput):
        return study.answer(session_id, body.token, body.answer)

    @app.post("/api/sessions/{session_id}/next")
    def next_question(session_id: str):
        return study.next_page(session_id)

    @app.post("/api/sessions/{session_id}/finish")
    def finish_session(session_id: str):
        return study.finish(session_id)

    return app


def main():
    parser = argparse.ArgumentParser(description="Kana, aplicación local de repaso.")
    parser.add_argument("--port", type=int, default=PORT, help="Puerto en 127.0.0.1.")
    parser.add_argument("--days-ahead", type=int, default=0, help="Adelanta el reloj local para desarrollo.")
    parser.add_argument("--data-dir", type=Path, default=ROOT / "data", help="Carpeta de progreso y copias.")
    parser.add_argument("--no-browser", action="store_true", help="Arranca sin abrir una pestaña.")
    args = parser.parse_args()
    if not 1 <= args.port <= 65535 or args.days_ahead < 0:
        parser.error("Elige un puerto válido y un adelanto de cero o más días.")
    app = create_app(args.data_dir.resolve(), SystemClock(args.days_ahead))
    url = f"http://{HOST}:{args.port}"
    server = uvicorn.Server(uvicorn.Config(app, host=HOST, port=args.port, proxy_headers=False))

    def open_when_ready():
        # El navegador espera a que Uvicorn tenga el puerto abierto.
        while not server.started and not server.should_exit:
            sleep(0.1)
        if server.started:
            webbrowser.open(url)

    if not args.no_browser:
        Thread(target=open_when_ready, daemon=True).start()
    server.run()
    if not server.started:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
