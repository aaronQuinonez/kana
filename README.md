# Kana

Aplicación local de repaso de hiragana y katakana. FastAPI escucha únicamente en `127.0.0.1`. Los archivos de la interfaz y el progreso se quedan en el equipo, sin cuentas ni telemetría.

La [demostración en GitHub Pages](https://aaronquinonez.github.io/kana/) permite revisar la interfaz y probar sus ejercicios usando datos de ejemplo en memoria. Comparte la interfaz de la aplicación local y reinicia la demostración al recargar la página.

## Arranque

Se necesita Python **3.11 o posterior**. En Ubuntu, la instalación de Python debe incluir `venv` (paquete `python3-venv` con el Python del sistema).

1. **Ubuntu** — abre esta carpeta y ejecuta `./run.sh`. **Windows 10/11** — abre `run.bat` o ejecútalo desde la terminal.
2. El lanzador crea `.venv` si hace falta, instala las dependencias y abre [Kana en el navegador](http://127.0.0.1:8765). Para cerrar el servidor, pulsa Ctrl+C en la terminal.

El uso diario funciona sin internet. La primera instalación obtiene las dependencias del índice configurado en pip. Para instalar también sin conexión, coloca en `wheelhouse/` los wheels de `requirements.txt` y sus dependencias transitivas, preparados para tu sistema y versión de Python. El lanzador usará ese directorio sin consultar el índice. Este proyecto se entrega sin wheels empaquetados.

## Cómo estudiar

- **Prueba de nivel.** Puedes saltarla y empezar desde cero. Evalúa 92 kana básicos. Si cierras la sesión antes de acabar, en el próximo intento se muestran los que quedaron pendientes.
- **Sesión de hoy.** Reserva unas plazas para tarjetas nuevas y pone primero los repasos más antiguos. Si se acumulan repasos, puedes hacer una sesión solo de repaso. Las respuestas se guardan al contestar.
- **Práctica libre.** Puedes elegir grupos bloqueados o trabajar los pares de Mis confusiones. Los aciertos lentos en tarjetas del cajón 0 conservan el cajón y programan un repaso. Si quedan pocas preguntas, una tarjeta fallada se muestra al final aunque no haya tres más.
- **Progreso.** Las nuevas de cada silabario se abren por peldaños. Cada grupo del peldaño anterior debe alcanzar el umbral. Una vez desbloqueado, el grupo conserva el acceso. Repasas una tarjeta ya aprendida aunque cambie el dominio de su grupo.
- **Teclado.** Pulsa **1–4** en las preguntas de selección y **Enter** para enviar el texto o continuar. **Terminar** cierra la sesión y muestra el resumen.

## Ajustes y datos

Los números de estudio parten de [config.json](config.json). Ajustes permite guardar un cupo y un tamaño de sesión propios. El día de estudio empieza a las 04:00 por defecto.

El progreso vive en `data/progress.db`. Puedes descargar un JSON desde Ajustes e importarlo en la misma versión. Importar reemplaza el progreso y los ajustes tras una confirmación. Reiniciar borra el estado que usa la app. El servidor crea un JSON en `data/backups/` al arrancar o al comprobar que toca la copia semanal. Conserva las cuatro más recientes.

Para simular días con un progreso separado, usa `./run.sh --days-ahead 8 --data-dir data/simulacion` en Ubuntu o `run.bat --days-ahead 8 --data-dir data/simulacion` en Windows. También puedes pasar `--port` o `--no-browser`.

## Dependencias directas

- **FastAPI** sirve las pantallas y gestiona las rutas de la API local.
- **Pydantic** valida los datos que envían los formularios al servidor.
- **Uvicorn** ejecuta el servidor HTTP en loopback.

La interfaz usa HTML, CSS y JavaScript del navegador. SQLite, la creación del entorno virtual y las pruebas usan la biblioteca estándar de Python.

## Pruebas y código

Tras el primer arranque, ejecuta `.venv/bin/python -m unittest discover -s tests` en Ubuntu o `.venv\Scripts\python.exe -m unittest discover -s tests` en Windows. La prueba de humo abre un puerto local temporal y usa una base separada.

Consulta [la guía del código](docs/CODIGO.md) para ver cómo se relacionan las cinco capas y [el registro de desarrollo](docs/PROGRESS-DEV.md) para los resultados de verificación.
