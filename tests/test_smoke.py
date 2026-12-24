"""Arranca el servidor real en loopback y comprueba las seis pantallas."""

from importlib.util import find_spec
import json
from pathlib import Path
import socket
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from unittest import TestCase, SkipTest
from urllib.request import Request, urlopen


class ServerSmokeTests(TestCase):
    @classmethod
    def setUpClass(cls):
        # Puerto elegido por el sistema para evitar interferir con la app del usuario.
        try:
            with socket.socket() as reservation:
                reservation.bind(("127.0.0.1", 0))
                port = reservation.getsockname()[1]
        except PermissionError as error:
            raise SkipTest("El entorno no permite abrir sockets de loopback.") from error
        if any(find_spec(name) is None for name in ("fastapi", "uvicorn", "pydantic")):
            raise SkipTest("Faltan las dependencias de requirements.txt.")
        folder = TemporaryDirectory()
        cls.addClassCleanup(folder.cleanup)
        cls.url = f"http://127.0.0.1:{port}"
        log = (Path(folder.name) / "server.log").open("w+", encoding="utf-8")
        cls.addClassCleanup(log.close)
        root = Path(__file__).resolve().parent.parent
        process = subprocess.Popen(
            [sys.executable, "-m", "app.server", "--port", str(port), "--no-browser", "--data-dir", folder.name],
            cwd=root, stdout=log, stderr=subprocess.STDOUT,
        )

        def stop():
            if process.poll() is None:
                process.terminate()
                try:
                    process.wait(timeout=5)
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()

        cls.addClassCleanup(stop)
        deadline = monotonic() + 12
        while process.poll() is None and monotonic() < deadline:
            try:
                with urlopen(cls.url + "/api/home", timeout=1) as response:
                    if response.status == 200:
                        return
            except OSError:
                sleep(0.05)
        log.seek(0)
        raise AssertionError(f"El servidor local no inició.\n{log.read()}")

    def test_all_screens_and_static_files(self):
        for path in ("/", "/sesion", "/practica", "/progreso", "/ajustes", "/nivel", "/vocabulario", "/mis-palabras"):
            with self.subTest(path=path), urlopen(self.url + path, timeout=4) as response:
                self.assertEqual(response.status, 200)
                self.assertIn(b'<main class="frame"', response.read())
        for path in ("/static/app.js", "/static/style.css"):
            with urlopen(self.url + path, timeout=4) as response:
                self.assertEqual(response.status, 200)
                self.assertTrue(response.read())

    def test_api_records_a_review_and_returns_progress(self):
        def request(path, data=None):
            payload = None if data is None else json.dumps(data).encode()
            request = Request(self.url + "/api/" + path, data=payload,
                              headers={"Content-Type": "application/json"})
            with urlopen(request, timeout=4) as response:
                return json.load(response)

        home = request("home")
        self.assertEqual(home["placement_total"], 92)
        self.assertIsInstance(request("settings")["session_size"], int)
        intro = request("sessions", {"mode": "today"})
        session_path = "sessions/" + intro["session"]
        question = request(session_path + "/present", {})
        feedback = request(session_path + "/answer", {"token": question["token"], "answer": intro["romaji"]})
        self.assertTrue(feedback["correct"])
        self.assertEqual(request(session_path + "/finish", {})["correct"], 1)
        self.assertEqual(len(request("progress")["cards"]), 241)
        self.assertEqual(len(request("export")["review_log"]), 1)
        self.assertEqual(len(request("vocabulary")["lessons"]), 23)
        own = request("words", {"jp": "猫玉", "reading": "ねこだま", "es": "bola felina"})
        self.assertTrue(own["id"].startswith("u-"))
        self.assertNotIn("jp", request("vocabulary?lesson=0")["words"][0])
        quiz = request("sessions", {"mode": "quiz", "lessons": [1]})
        self.assertEqual((quiz["total"], quiz["exercise"]), (12, "V1"))
        request("sessions/" + quiz["session"] + "/answer", {"token": quiz["token"], "answer": None})
        self.assertEqual(request("progress")["word_failures"][0]["count"], 1)
