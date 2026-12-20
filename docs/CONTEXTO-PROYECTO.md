# Contexto del proyecto Japonés / Kana

**Fecha de corte:** 19 de diciembre de 2026  
**Propósito:** Transferir a ChatGPT el contexto del proyecto, las decisiones implementadas, el estado de las fases y las instrucciones para continuar el desarrollo. Este documento se basa en los archivos existentes y en la verificación realizada por Codex el 14 de diciembre de 2026.

## 1. Objetivo y alcance

El proyecto reúne el material de estudio de japonés de Genki I y Genki II y una aplicación local de repaso llamada **Kana**. El material está organizado en archivos JSON consultables por lección. Kana es la aplicación funcional de la Fase 1, centrada en aprender y repasar hiragana y katakana mediante un sistema de repetición espaciada por cajones (archivero), ejercicios progresivos y registro del rendimiento.

La aplicación tiene interfaz en español y está orientada al estudio individual. Funciona en el navegador del propio equipo, con un servidor FastAPI local, almacenamiento SQLite y una interfaz HTML, CSS y JavaScript. El uso diario es sin internet, cuentas ni telemetría. La primera instalación puede requerir acceso al índice de paquetes de Python.

El directorio de trabajo del usuario es `/home/aaronqd/Escritorio/japones`, en Ubuntu 24.04.5 LTS. El proyecto incluye lanzadores para Ubuntu y Windows 10/11. La zona horaria del contexto del usuario es America/Lima. La Fase 1 está implementada y verificada en Ubuntu; la ejecución en Windows sigue pendiente. Las fases posteriores y sus requisitos concretos están por definir con el usuario.

## 2. Instrucciones que deben conservarse

El archivo `AGENTS.md` de la raíz dice exactamente:

> ## Material de Genki
>
> - NUNCA abras los PDF. Usa content/ (empieza por content/INDEX.md).
> - Lee solo el archivo de la lección que necesites.

El usuario también ha pedido expresamente conservar `data/progress.db` y usar una base temporal para verificar la aplicación y sus pruebas HTTP. Nunca utilizar el progreso real como base de pruebas, importación experimental, reinicio ni simulación de fechas. Las copias automáticas viven en `data/backups/` y forman parte de los datos de estudio.

Al continuar una tarea, consultar primero los archivos relevantes y trabajar con el código y la documentación existente. Si el sandbox local impide abrir sockets de loopback o escribir archivos necesarios para una prueba, solicitar permiso puntual para esa operación. El usuario consultó cómo conceder permisos reutilizables y aclaró después que utilizará la aplicación de ChatGPT en vez de Codex CLI. Las opciones de esa aplicación dependen de la modalidad de acceso local que tenga disponible.

En un chat que reciba archivos adjuntos, este documento aporta el contexto, pero la revisión de código concreto requiere que los archivos correspondientes estén disponibles. Un resultado de prueba debe declararse como ejecutado únicamente cuando haya salido de una ejecución real. Para realizar una nueva fase, confirmar o recibir sus requisitos concretos.

## 3. Fases 0 y 0.5. Material de Genki

Estas fases prepararon el contenido estructurado, la validación y el mapa de ejercicios. El registro en `content/PROGRESS.md` documenta las 23 lecciones como completadas. `content/REPORT.md` documenta el chequeo general de las 23 lecciones con **0 errores y 1 aviso**.

| Contenido | Cantidad documentada |
| --- | ---: |
| Lecciones de Genki I (L01–L12) | 12 |
| Lecciones de Genki II (L13–L23) | 11 |
| Entradas de vocabulario | 1394 |
| Entradas de kanji | 317 |
| Patrones de gramática | 140 |
| Hiragana | 104 |
| Katakana | 137 |
| Total de kana | 241 |

El aviso se refiere a L17, que contiene 15 kanji frente a los 14 de la lista de referencia, puesto que la tabla de la edición española incluye también 写. Esta diferencia está documentada y contemplada por el validador.

### 3.1. Organización del contenido

- `content/INDEX.md` es el punto de entrada obligatorio.
- `content/genki1/L01.json` hasta `L12.json` contienen las lecciones de Genki I.
- `content/genki2/L13.json` hasta `L23.json` contienen las lecciones de Genki II.
- `content/kana.json` contiene las grafías, rōmaji y grupos para ambos silabarios.
- `content/kana-confusables.json` contiene grupos de grafías visualmente parecidas.
- `content/workbook-map.md` resume los tipos de ejercicios de los cuadernos según la lección.
- `content/check_genki.py` valida la estructura, los conteos, los identificadores, las grafías y las lecturas de los JSON de lección.
- `content/PROGRESS.md` es el registro de las fases 0 y 0.5.
- `content/REPORT.md` contiene los resultados de validación, conteos por lección y el aviso documentado.

### 3.2. Estructura de las lecciones

Según el validador, cada lección tiene `book`, `lesson`, `title`, y las colecciones `vocab`, `kanji` y `grammar`. Los IDs de entradas siguen el patrón `g{libro}-l{lección:02}-{v|k|g}{número:03}`.

- Vocabulario: `id`, `jp` (forma japonesa), `reading` (lectura en kana), `es` (significado) y `pos` (categoría).
- Kanji: `id`, `char`, `meaning_es`, `on`, `kun` y ejemplos.
- Gramática: `id`, `title`, `pattern`, `summary_es` y uno o dos ejemplos.
- Los ejemplos contienen `jp`, `reading` y `es`.

L01 y L02 usan kana y tienen `kanji: []`. L01 incluye saludos y números introductorios señalados con `section: "intro"`. L01 tiene 49 entradas de esa sección. Desde L03 se incorpora la sección de lectura y escritura de kanji.

Para validar la lección concreta que se esté trabajando, por ejemplo:

```bash
python3 content/check_genki.py 1
```

El informe original ya contiene la validación general. La preparación de este documento consultó el índice, los informes y el código del validador para respetar la consulta selectiva por lección.

### 3.3. Catálogo de kana

| Grupo (clave) | Hiragana | Katakana |
| --- | ---: | ---: |
| Básicos (`base`) | 46 | 46 |
| Dakuten (`dakuten`) | 20 | 20 |
| Handakuten (`handakuten`) | 5 | 5 |
| Yōon (`yoon`) | 21 | 21 |
| Yōon sonoros (`yoon-voiced`) | 12 | 12 |
| Extendidas (`extended`) | 0 | 33 |
| Total | 104 | 137 |

Las 33 formas extendidas de katakana pertenecen a `combinados` en el JSON. El catálogo de la aplicación utiliza `kana.json` y `kana-confusables.json`. Los IDs se calculan a partir del silabario y los puntos de código Unicode, con el formato `kana-{script}-{hex[-hex...]}`. Estos IDs son persistentes y se relacionan con el progreso guardado.

## 4. Fase 1. Aplicación Kana

Se desarrolló en tres hitos: motor y reloj; datos y ejercicios; interfaz y arranque. Los tres están implementados.

### 4.1. Plataforma y dependencias

- Python 3.11 o posterior y módulo `venv`.
- Dependencias directas de `requirements.txt`: `fastapi>=0.115.12,<1`, `pydantic>=2.7,<3` y `uvicorn>=0.34.3,<1`.
- Entorno virtual local `.venv/`. En el Ubuntu del usuario, el 19 de diciembre de 2026 se comprobó Python 3.12.3, FastAPI 0.168.1, Pydantic 2.14.4 y Uvicorn 0.57.0.
- SQLite 3, pruebas con `unittest` y demás utilidades de la biblioteca estándar.
- Frontend con HTML, CSS y JavaScript nativos. Los archivos estáticos se entregan desde FastAPI.

El servidor escucha exclusivamente en `127.0.0.1`; su puerto por defecto es 8765. Las rutas HTML comparten el mismo documento y JavaScript se encarga de navegar entre vistas. Todo el progreso se guarda localmente.

### 4.2. Mapa del código

| Archivo | Responsabilidad |
| --- | --- |
| `app/config.py` | Dataclass inmutable Config y validación de config.json. |
| `app/clock.py` | Fecha local de estudio, cronómetro monótono, reloj inyectable y simulación de días. |
| `app/content.py` | Item, Catalog, IDs estables, distractores parecidos y desbloqueo de grupos. |
| `app/engine.py` | Card, grade, place, due_cards, build_session, Entry, Retry y Queue. Motor puro. |
| `app/exercises.py` | Registro EXERCISES, generación de preguntas, variantes del rōmaji y evaluación. |
| `app/store.py` | SQLite, transacciones, esquema, ajustes, confusiones, historial y copias. |
| `app/study.py` | Coordinación de catálogo, motor, reloj, ejercicios, almacenamiento y sesión actual. |
| `app/server.py` | FastAPI, rutas de la API, archivos estáticos, copias automáticas y arranque Uvicorn. |
| `app/static/index.html` | Estructura, navegación, región principal y avisos accesibles. |
| `app/static/app.js` | Navegación, solicitudes HTTP, preguntas, feedback, resumen, progreso y ajustes. |
| `app/static/style.css` | Diseño adaptable, tema del sistema y estilos de las seis pantallas. |
| `config.json` | Parámetros de estudio y política de copias. |
| `launch.py` | Preparación del entorno virtual, dependencias y ejecución de app.server. |
| `run.sh`, `run.bat` | Entradas habituales de Ubuntu y Windows. |
| `tests/` | Pruebas del motor, contenido, ejercicios, coordinación, almacenamiento y HTTP. |
| `README.md` | Guía de usuario e instalación. |
| `docs/CODIGO.md` | Guía de las estructuras del código. |
| `docs/PROGRESS-DEV.md` | Registro histórico de los tres hitos de desarrollo. |

Flujo de una respuesta: el navegador hace una solicitud HTTP a FastAPI, Study valida el turno y llama al ejercicio correspondiente, el motor calcula la ficha actualizada y Store guarda la ficha, el historial y la confusión en una transacción. Tras completarse la escritura, Study actualiza la cola en memoria y devuelve el feedback.

Study conserva una sola sesión activa en memoria. Un RLock serializa las operaciones que cambian la sesión. Cada turno cuenta con un token único y conserva el resultado ya procesado, lo que permite devolver ese resultado si se repite la petición de respuesta. Las preguntas nuevas muestran una introducción antes de iniciar el cronómetro.

### 4.3. Reglas de repetición espaciada

Los seis cajones y sus intervalos están definidos en `config.json`.

| Cajón | Intervalo por defecto |
| --- | --- |
| 0 | Nuevo. Si se presenta y permanece en 0, se programa para dentro de 1 día. |
| 1 | 1 día |
| 2 | 3 días |
| 3 | 7 días |
| 4 | 14 días |
| 5 | 30 días, considerado dominado |

- Una tarjeta es nueva cuando está en cajón 0 y su fecha de repaso es nula.
- En estudio normal, una respuesta correcta en 6000 ms o menos sube un cajón, hasta el 5.
- Un acierto más lento mantiene el cajón y programa el repaso correspondiente.
- Un fallo lleva al cajón 1 y programa un repaso al día siguiente.
- El fallo se vuelve a presentar dentro de la sesión, normalmente tras 3 a 5 respuestas intermedias. Si se agotan las otras preguntas, se repite al final.
- Los reintentos practican la corrección sin volver a mover el cajón o su fecha. Se registran en el historial; los errores incrementan el contador de fallos.
- El día de estudio empieza a las 04:00 de la hora local. Antes de ese momento cuenta el día anterior.
- Las fechas de repaso se ordenan de más antigua a más reciente; en empate se da prioridad a las tarjetas con fallo pendiente.
- La sesión de hoy reserva plazas para nuevas elegibles, respetando el cupo diario y manteniendo al menos una plaza para repaso si lo hay. Por defecto, 5 nuevas y 30 tarjetas distintas por sesión.
- La opción «Solo repasos» selecciona tarjetas vencidas. La alerta de acumulación aparece cuando el número de vencidas supera el doble del tamaño de sesión.
- La racha cuenta días consecutivos de actividad hasta hoy o ayer.

### 4.4. Desbloqueo de grupos y prueba de nivel

Cada silabario progresa independientemente. Los peldaños son:

1. Básicos.
2. Dakuten y handakuten.
3. Yōon.
4. Yōon sonoros y extendidas, según las grafías disponibles en el silabario.

Para acceder al peldaño siguiente hay que alcanzar el 80 % de tarjetas en cajón 2 o superior en cada grupo del peldaño anterior. El desbloqueo conseguido se guarda de forma permanente. Los repasos ya programados siguen disponibles, y la práctica libre permite escoger grupos aunque aún estén bloqueados para la sesión de hoy.

La prueba de nivel evalúa los 92 kana básicos en orden aleatorio mediante escritura del rōmaji, sin reintentos dentro de esa prueba. Los aciertos en hasta 4000 ms se sitúan en el cajón 4; los más lentos en el cajón 2; los fallos dejan el kana nuevo en el cajón 0. Los resultados se guardan al responder. El usuario puede saltar la prueba o continuar posteriormente con los kana pendientes. El nivel no consume plazas del cupo diario de nuevas.

### 4.5. Ejercicios y confusiones

El tipo de ejercicio se decide en función del cajón.

| Clave | Estímulo y respuesta |
| --- | --- |
| `recognize` | Mostrar kana y seleccionar el rōmaji correcto. |
| `recall` | Mostrar rōmaji y seleccionar el kana correcto. |
| `write` | Mostrar kana y escribir el rōmaji. |

En cajón 0 se usa reconocimiento. En cajones 1 y 2 se alternan reconocimiento y recuerdo. Desde el cajón 3 se alternan recuerdo y escritura. Las preguntas de selección ofrecen cuatro opciones por defecto.

La evaluación escrita aplica normalización Unicode NFKC, eliminación de espacios exteriores e insensibilidad a mayúsculas. Admite variantes de romanización por grafía (por ejemplo, shi/si). La construcción de distractores evita opciones duplicadas o respuestas ambiguas; en recuerdo se priorizan grafías parecidas. Una confusión se registra cuando la respuesta errónea identifica otro kana de forma inequívoca. «No sé» se representa con `null` y registra un fallo.

Los modos de sesión son `today`, `reviews`, `placement`, `practice` y `similar`. La práctica de confusiones usa pares que el usuario confundió realmente. Las respuestas de la práctica libre también afectan al progreso.

### 4.6. Parámetros configurables

Valores de `config.json` a la fecha de corte:

```json
{
  "intervals_days": [0, 1, 3, 7, 14, 30],
  "new_retry_days": 1,
  "fast_ms": 6000,
  "placement_fast_ms": 4000,
  "placement_fast_box": 4,
  "placement_slow_box": 2,
  "failure_box": 1,
  "day_starts_hour": 4,
  "new_per_day": 5,
  "session_size": 30,
  "new_per_day_max": 241,
  "session_size_max": 241,
  "retry_gap": [3, 5],
  "backlog_multiplier": 2,
  "unlock_percent": 80,
  "unlock_min_box": 2,
  "advanced_from_box": 3,
  "options_count": 4,
  "top_failures": 10,
  "backup_interval_days": 7,
  "backup_keep": 4,
  "backup_check_seconds": 3600
}
```

Los valores efectivos de cupo diario y tamaño de sesión pueden estar personalizados en SQLite desde Ajustes. La configuración anterior refleja los valores iniciales del proyecto.

## 5. Persistencia y protección del progreso

La base real es `data/progress.db`. El esquema tiene versión 1, almacenada mediante `PRAGMA user_version`. Los campos y tablas actuales son:

| Tabla | Campos |
| --- | --- |
| `items_state` | item_id, box, due_date, streak, lapses, first_seen, last_seen |
| `review_log` | id, item_id, ts, study_date, exercise, correct, response_ms, answer, introduced |
| `confusions` | shown_id, answered_id, count, last_ts |
| `settings` | key, value |

Los ajustes incluyen `new_per_day`, `session_size`, `placement_done` y `unlocked_groups`. Las tarjetas sin evaluaciones se representan mediante los valores iniciales de Card; la vista de progreso combina el catálogo completo con el estado persistido. El ID del ítem identifica la misma tarjeta entre sesiones y entre dispositivos con la misma versión del contenido.

- Cada evaluación se guarda como operación transaccional que puede incluir estado, historial, confusión y ajustes.
- La exportación JSON contiene las tres tablas de progreso, el objeto de ajustes y `schema_version`.
- La restauración comprueba versión del esquema, claves, tipos, IDs conocidos, fechas y restricciones SQLite. Reemplaza el progreso en una transacción, después de la confirmación del usuario en la interfaz.
- Reiniciar elimina los registros del progreso y restablece ajustes. La interfaz exige confirmación y el endpoint requiere `confirm: true`.
- Se comprueba si corresponde una copia automática al arrancar y cada hora. El intervalo es de siete días de estudio y se conservan cuatro copias. Se escribe un archivo temporal y se mueve a su destino completo.
- `.gitignore` excluye `data/`, PDF, entornos virtuales, cachés Python y `wheelhouse/`.

Una modificación futura del contenido debe tener en cuenta los identificadores ya registrados. Cambiar el esquema exige definir una estrategia de compatibilidad, migración y exportación con el usuario.

## 6. Interfaz y API local

La aplicación ofrece seis rutas de pantalla.

| Ruta | Función |
| --- | --- |
| `/` | Inicio, sesión de hoy, repasos, alerta de acumulación y racha. |
| `/nivel` | Prueba de nivel inicial, continuación y salto. |
| `/sesion` | Presentación de tarjetas, pregunta, feedback, resumen y finalización. |
| `/practica` | Selección de silabarios y grupos, práctica de confusiones. |
| `/progreso` | Cuadrículas de kana por cajón, porcentaje dominado, racha, top de fallos y pares confundidos. |
| `/ajustes` | Cupo, tamaño de sesión, exportación, importación y reinicio con confirmación. |

El frontend permite usar las teclas 1–4 para opciones y Enter para enviar texto o continuar. Tiene tema del sistema, navegación de historial y gestión de errores de conexión. La primera visita a Inicio dirige a la prueba de nivel cuando está pendiente.

### Endpoints actuales

Todas las rutas de API tienen el prefijo `/api`.

| Método y ruta | Función |
| --- | --- |
| GET /home | Fecha, nuevas, repasos, racha, acumulación y prueba de nivel. |
| GET /progress | Los 241 kana, cajones, desbloqueos, fallos y confusiones. |
| GET /settings | Preferencias y límites. |
| PUT /settings | Guardar new_per_day y session_size. |
| GET /export | Descargar la copia JSON. |
| POST /import | Restaurar desde una copia JSON. |
| POST /reset | Reiniciar con confirmación explícita. |
| POST /placement/skip | Cerrar la prueba de nivel. |
| GET /sessions/current | Consultar la sesión activa. |
| POST /sessions | Crear sesión con mode y, si corresponde, scripts y groups. |
| POST /sessions/{session_id}/present | Pasar de introducción a pregunta y comenzar el cronómetro. |
| POST /sessions/{session_id}/answer | Calificar el token y answer (texto o null). |
| POST /sessions/{session_id}/next | Mostrar la siguiente pantalla. |
| POST /sessions/{session_id}/finish | Finalizar y devolver resumen. |

La API devuelve las etapas `intro`, `question`, `feedback` y `summary`. FastAPI valida las entradas con Pydantic. Las operaciones inválidas del motor devuelven HTTP 400, y las sesiones o preguntas caducadas HTTP 409. La validación de Pydantic puede devolver HTTP 422. Se permiten hosts locales 127.0.0.1 y localhost. Se comprueba el origen de peticiones de escritura iniciadas desde un navegador, se añade CSP y la API usa Cache-Control no-store. Las rutas automáticas de documentación OpenAPI están deshabilitadas.

## 7. Arranque local y pruebas

Arranque habitual en Ubuntu desde la raíz del proyecto:

```bash
./run.sh
```

En Windows, ejecutar `run.bat`. El lanzador crea `.venv` si hace falta, instala las dependencias al cambiar la huella de requirements.txt y abre el navegador cuando Uvicorn está listo. Cuando existe un directorio `wheelhouse/`, pip utiliza los wheels locales sin consultar el índice. El servidor se detiene con Ctrl+C.

Para un ensayo aislado en Ubuntu, desde una terminal local:

```bash
kana_test_dir="$(mktemp -d)"
./run.sh --no-browser --port 8766 --data-dir "$kana_test_dir"
```

Desde otra terminal, mientras siga en ejecución:

```bash
curl -f http://127.0.0.1:8766/api/home
curl -f http://127.0.0.1:8766/
```

8766 es un ejemplo de puerto alternativo. Usar uno libre y mantener abierta la terminal hasta completar el ensayo. Para simular ocho días adicionales, añadir `--days-ahead 8` manteniendo un directorio temporal separado. El parámetro altera el reloj de estudio, con independencia del cronómetro que mide la duración de respuestas.

### Suite de pruebas existente

En Ubuntu, después de preparar `.venv`:

```bash
.venv/bin/python -B -m unittest discover -s tests -v
```

En Windows:

```bat
.venv\Scripts\python.exe -B -m unittest discover -s tests -v
```

| Archivo | Pruebas | Cobertura |
| --- | ---: | --- |
| `tests/test_engine.py` | 7 | 60 días de repaso, reglas de cajón, tiempos, fallos, prioridades, cupos, reintentos y corte del día. |
| `tests/test_kana.py` | 4 | Variantes, normalización, opciones inequívocas, confusiones y desbloqueo independiente. |
| `tests/test_store.py` | 2 | Equivalencia de exportación y restauración, rotación de copias. |
| `tests/test_study.py` | 3 | 92 respuestas de nivel, flujo de aprendizaje, reintentos, persistencia, prioridad al día siguiente y práctica libre. |
| `tests/test_smoke.py` | 2 | Servidor HTTP real en loopback, seis rutas, estáticos, sesión y persistencia. |
| **Total** | **18** | |

Para ejecutar únicamente las pruebas de humo HTTP:

```bash
.venv/bin/python -B -m unittest discover -s tests -p test_smoke.py -v
```

El test abre un puerto elegido por el sistema y utiliza un TemporaryDirectory como directorio de datos. Arranca Uvicorn en un subproceso, espera a HTTP 200 de /api/home, verifica las pantallas y el flujo de sesión, y detiene el servidor al terminar. Si falta una dependencia o el entorno impide crear sockets TCP, la clase de pruebas puede aparecer como omitida. Una omisión no acredita el arranque HTTP.

## 8. Evidencia de verificación y pendientes

### Resultados reales del 14 de diciembre de 2026

Codex ejecutó las pruebas en Ubuntu 24.04.5 LTS con Python 3.12.3 y las dependencias instaladas. Las 16 pruebas funcionales pasaron inicialmente; la clase HTTP fue omitida por las restricciones de loopback del sandbox. El usuario autorizó una ejecución puntual fuera del sandbox para comprobar HTTP y el lanzador con bases temporales.

- Las 2 pruebas HTTP pasaron en la ejecución autorizada. En conjunto, las 18 pruebas pasaron.
- Las seis rutas de pantalla (`/`, `/sesion`, `/practica`, `/progreso`, `/ajustes`, `/nivel`) devolvieron HTTP 200, así como JavaScript y CSS.
- El flujo HTTP una sesión, la respuesta acertada y su resumen se ejecutaron correctamente; se verificaron los 241 kana en progreso y un registro de repaso en la exportación JSON.
- El lanzador habitual `./run.sh` arrancó con `--no-browser` y un directorio creado en /tmp, en `127.0.0.1:55045`. GET / y GET /api/home retornaron HTTP 200; /api/home informó 92 kana básicos en nivel.
- Se confirmó que se creó el esquema temporal y que `PRAGMA integrity_check` devolvió `ok`.
- Se detuvieron los procesos de prueba.
- El SHA-256 de `data/progress.db` fue idéntico antes y después de las pruebas. En esta revisión del 19 de diciembre volvió a coincidir con el de aquella verificación.

**Nota para el historial:** `docs/PROGRESS-DEV.md` todavía termina indicando que la prueba de humo HTTP queda pendiente. La ejecución registrada arriba es posterior a esa nota. La fase de comprobación HTTP en Ubuntu se completó el 14 de diciembre.

Los hitos históricos también registran cobertura del 100 % de líneas ejecutables del motor mediante trace, comprobaciones de sintaxis de Python, JavaScript y run.sh, y una comprobación de las vistas JavaScript mediante un modelo del DOM con respuestas simuladas. Esos resultados proceden de docs/PROGRESS-DEV.md.

### Pendientes y limitaciones

- Prueba de arranque y funcionamiento en Windows 10/11.
- Validación visual e interactiva en un navegador real. Los tests HTTP y de DOM simulado cubren las rutas y flujos, pero no acreditan todos los aspectos visuales o de interacción.
- Historial de versiones y commits. El registro de las fases documenta que .git estaba montado en solo lectura; durante la revisión del 19 de diciembre git status volvió a indicar que no detecta un repositorio y .git no estaba visible para la sesión. La situación debe comprobarse desde el entorno en el que se vaya a trabajar.
- Las pruebas de esta sección son históricas. La elaboración del informe fue una revisión de archivos y versiones el 19 de diciembre, sin una nueva ejecución de la suite.
- No hay una especificación de la Fase 2 en los documentos consultados. El contenido Genki para fases posteriores existe y está validado; la aplicación de la Fase 1 utiliza únicamente los dos archivos del catálogo kana.

## 9. Cómo incorporar este contexto en ChatGPT

Adjuntar este Markdown al nuevo chat o a los archivos del proyecto en ChatGPT. Se recomienda adjuntar también README.md, AGENTS.md, docs/CODIGO.md y config.json cuando se trabaje sobre la aplicación.

Para modificar código, aportar los archivos concretos de app/ y tests/ que exija la tarea, así como requirements.txt y el lanzador cuando sea pertinente. Para una consulta académica aportar content/INDEX.md y únicamente el JSON de la lección requerida. Para una tarea de Kana, aportar content/kana.json y content/kana-confusables.json si se requiere verificar grafías o contenido.

El informe está pensado para transferirse sin el historial de estudio personal, las copias, el entorno virtual, las credenciales ni los libros PDF.

### Mensaje inicial listo para copiar

> Este es el contexto de mi proyecto de estudio de japonés y la aplicación local Kana. Lee el informe adjunto y úsalo como contexto persistente para las siguientes tareas. Las fases 0 y 0.5 prepararon el material estructurado de Genki. La Fase 1 de Kana está implementada y fue verificada en Ubuntu con 18 pruebas, incluyendo HTTP real. Conserva las reglas de estudio y la arquitectura existente. Sigue AGENTS.md: nunca abras los PDF, empieza por content/INDEX.md y lee únicamente el archivo de la lección que necesites. Protege mi data/progress.db. Para pruebas, utiliza un directorio temporal y pide aprobación puntual si el acceso local está bloqueado. Consulta los archivos relevantes para cada cambio, respeta los IDs persistentes y distingue los resultados comprobados de los pendientes. Te indicaré la siguiente tarea o fase.

## 10. Referencias internas para continuar

- README.md — uso, instalación y pruebas.
- AGENTS.md — instrucciones del usuario para consultar Genki.
- docs/CODIGO.md — arquitectura y estructuras.
- docs/PROGRESS-DEV.md — historial de desarrollo de Kana.
- content/INDEX.md — índice del material Genki.
- content/PROGRESS.md y content/REPORT.md — evidencia de las fases 0 y 0.5.
- content/workbook-map.md — tipos de ejercicios por lección.
- config.json — parámetros exactos del motor.
- Código de app/ y tests/ — fuente de verdad del comportamiento implementado.

Este documento reúne el contexto obtenido del repositorio y de las verificaciones previas de Codex. Su fecha de corte permite contrastar el informe con los cambios que el usuario realice después.
