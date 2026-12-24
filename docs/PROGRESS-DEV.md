# Progreso de desarrollo

1. Motor y reloj. Probar las reglas del archivero antes de implementar.
2. Datos y ejercicios. Integrar contenido, SQLite, evaluación y prueba de nivel.
3. Interfaz y arranque. Probar la sesión completa y documentar la instalación.

Git en esta sesión detecta un montaje de solo lectura en `.git/`.

## Hito 1 — Motor y reloj

- Hecho. Seis pruebas del motor pasan. Primero se comprobó que fallaban al faltar la implementación.
- Cubierto el límite diario, la prioridad por vencimiento y fallo, los reintentos, el corte diario y 60 días de repaso.
- Un acierto lento en el cajón inicial programa un repaso sin mover la tarjeta. Si quedan menos de tres preguntas, se reintenta al final.
- Commit local pendiente. `git init` sigue fallando porque `.git/` está en solo lectura.

## Hito 2 — Datos y ejercicios

- Hecho. Se cargan 241 kana y el registro aplica reconocimiento, recuerdo y escritura.
- SQLite guarda cada calificación junto con la confusión, los ajustes y el historial. Hay restauración transaccional y rotación de cuatro copias.
- Pasan 15 pruebas. Incluyen 92 respuestas de nivel, acceso libre a un grupo bloqueado, prioridad del fallo al día siguiente y equivalencia de exportación e importación.
- Commit local pendiente. Git sigue sin detectar un repositorio accesible y `.git/` es de solo lectura.

## Hito 3 — Interfaz y arranque

- Hecho. Se implementaron las seis pantallas, navegación por teclado, modo del sistema y lanzadores para Ubuntu y Windows.
- Una prueba de estrés reprodujo una demora fuera del intervalo de reintento. La cola ahora reserva turnos distintos y ordenados para las tarjetas falladas.
- Verificación final: 16 pruebas funcionales pasan. `trace` cubrió el 100 % de las líneas ejecutables del motor. Se comprobó la sintaxis de Python, JavaScript y `run.sh`.
- Las seis pantallas y el flujo de sesión pasaron una comprobación de JavaScript con un modelo del DOM y respuestas locales simuladas. El navegador de esta sesión no pudo arrancar.
- La prueba de humo HTTP queda pendiente. En Ubuntu, `run.sh` creó el entorno virtual, pero pip no pudo obtener FastAPI. La sesión también impide abrir sockets de loopback. Windows queda pendiente de ejecución.
- Los tres commits locales quedan pendientes. Al cerrar el hito, `git status` sigue sin detectar repositorio y `.git/` sigue montado en solo lectura.

## Verificación tras el primer arranque en Ubuntu

- El entorno virtual del proyecto ya tiene FastAPI 0.168.1 y Uvicorn 0.57.0. El primer arranque creó `data/progress.db`.
- La aplicación FastAPI real pasó en proceso el inicio, las seis rutas de pantalla, la entrega de CSS y JavaScript y un repaso completo con persistencia en una base temporal.
- Las 16 pruebas funcionales volvieron a pasar. La prueba de humo por HTTP sigue pendiente en Codex porque esta sesión no permite conexiones de loopback.

## Fase 2 · Vocabulario

### Hito 1 · Motor y migración

- Las dos pruebas iniciales fallaron por la ausencia de la planificación mixta y de la copia SQLite previa. Se implementaron ambas funciones y se comprobó el paso del esquema 1 al 2 y el retroceso ante un fallo de copia.
- Se generaron una base temporal y una exportación JSON con el código de Fase 1 antes de modificarlo. Migrar la primera e importar la segunda produjeron exportaciones idénticas. La copia previa mantuvo la versión 1 y superó la comprobación de integridad.

### Hito 2 · Datos y sesiones

- La validación automatizada cuenta 1.394 entradas, 29 duplicados y 1.365 tarjetas con 16 categorías. Se conserva el aviso de la Fase 0.5 sobre L17.
- Se excluyen de V1 y de la prueba rápida 74 tarjetas, incluidas dos con una variante de lectura compartida. Hay 72 coincidencias de lectura completa repartidas en 36 pares.
- La única interjección del libro requiere V3. Los distractores se buscan en la misma categoría desde la lección actual hacia las más cercanas. El detalle de las etiquetas y de la selección figura en [CODIGO.md](CODIGO.md).
- El motor recibió pruebas con reloj simulado durante 60 días, límites de introducción, orden de vencimiento, reintentos, pruebas de 0, 7, 11 y 12 aciertos y desbloqueos hasta L23.

### Hito 3 · Interfaz y verificación

- Vocabulario y Mis palabras permiten practicar, editar notas y gestionar fichas propias. Inicio, Práctica, Progreso y Ajustes incluyen ambos tipos. Se conserva la forma original en los datos y se presenta la lectura en kana.
- Ubuntu y Python 3.12. Las 30 pruebas pasaron, incluidas las dos HTTP en loopback con directorios temporales. Chrome probó la aplicación y una copia aislada de la demo, con revisión de Vocabulario a 375 y 1.440 píxeles. Se probaron notas, alta y edición, práctica, prueba rápida, progreso y ajustes.
- La huella de la base personal coincidió antes y después. La primera ejecución normal hará la copia y migración si la base es de la versión 1. Quedan pendientes Windows y la comprobación del despliegue en GitHub Pages.

### Publicación y archivos de esta entrega

En la revisión remota de `main` (commit `266c267`) había 30 archivos versionados bajo `content/` y 0 PDF. Git local no reconoció el repositorio. Se respetó el material privado existente. La exclusión de Git se aplica a archivos nuevos. Los archivos ya seguidos y el historial publicado requieren gestión independiente.

- Raíz modificada o nueva — `.gitignore`, `_config.yml`, `README.md`, `config.json`, `index.html`.
- Raíz eliminada — `.nojekyll`. Su eliminación permite que Pages aplique las exclusiones de `_config.yml` al construir desde la rama.
- Aplicación — `app/config.py`, `app/content.py`, `app/engine.py`, `app/exercises.py`, `app/vocabulary.py`, `app/server.py`, `app/store.py`, `app/study.py`.
- Interfaz y demo — `app/static/index.html`, `app/static/app.js`, `app/static/style.css`, `demo/api.js`.
- Pruebas — `tests/test_engine.py`, `tests/test_store.py`, `tests/test_study.py`, `tests/test_vocab.py`, `tests/test_smoke.py`, `tests/progress-v1.json`. El JSON contiene un repaso simulado.
- Documentación — `docs/CODIGO.md`, `docs/PROGRESS-DEV.md`.
