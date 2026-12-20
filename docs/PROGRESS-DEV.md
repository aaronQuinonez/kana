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
