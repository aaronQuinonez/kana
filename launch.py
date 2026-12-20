"""Crea el entorno virtual, instala las dependencias y arranca Kana."""

import hashlib
import os
from pathlib import Path
import subprocess
import sys
import venv

ROOT = Path(__file__).resolve().parent  # Directorio que contiene los lanzadores.
VENV = ROOT / ".venv"                   # Entorno virtual local, fuera del control de versiones.
REQUIREMENTS = ROOT / "requirements.txt"


def main() -> int:
    if sys.version_info < (3, 11):
        print("Kana necesita Python 3.11 o posterior.", file=sys.stderr)
        return 1

    folder, executable = ("Scripts", "python.exe") if os.name == "nt" else ("bin", "python")
    python = VENV / folder / executable  # Intérprete del entorno virtual para este sistema.
    if not python.is_file():
        print("Creando el entorno virtual de Kana…", flush=True)
        venv.EnvBuilder(with_pip=True).create(VENV)

    # La huella cambia cuando se edita la lista de dependencias.
    expected = hashlib.sha256(REQUIREMENTS.read_bytes()).hexdigest()
    installed = VENV / ".kana-requirements"
    if not installed.exists() or installed.read_text(encoding="utf-8") != expected:
        print("Instalando las dependencias de Kana…", flush=True)
        install = [str(python), "-m", "pip", "--disable-pip-version-check", "install", "-r", str(REQUIREMENTS)]
        wheels = ROOT / "wheelhouse"
        if wheels.is_dir():
            install.extend(("--no-index", "--find-links", str(wheels)))
        subprocess.run(install, cwd=ROOT, check=True)
        installed.write_text(expected, encoding="utf-8")

    return subprocess.run([str(python), "-m", "app.server", *sys.argv[1:]], cwd=ROOT).returncode


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.CalledProcessError) as error:
        print(f"No se pudo preparar Kana. {error}", file=sys.stderr)
        raise SystemExit(1)
    except KeyboardInterrupt:
        raise SystemExit(130)
