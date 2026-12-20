# Guía del código de Kana

## Contenido

En `app/content.py`, cada `Item` guarda `id` (texto estable), `tipo` (texto que selecciona ejercicios) y `datos` (diccionario de texto con el kana, su rōmaji, silabario y grupo). El ID usa los puntos de código del kana. Cada `Catalog` reúne `items` (diccionario por ID), `by_glyph` (diccionario por grafía) y `similar` (diccionario de tuplas con IDs de distractores). El catálogo lee `kana.json` y `kana-confusables.json`. `GROUP_TIERS` es una tupla de peldaños, cada uno con uno o más grupos.

## Motor

En `app/engine.py`, una `Card` es una ficha de archivero. `item_id` es la etiqueta de texto de la ficha. `box` es el número entero del cajón. `due_date` es el día local del próximo repaso, o `None` si la ficha todavía no tiene fecha. `streak` y `lapses` son enteros que cuentan aciertos seguidos de repaso y errores. `first_seen` y `last_seen` guardan fechas y horas de presentación evaluada.

`grade` recibe `correct` (sí o no), `elapsed_ms` (entero de milisegundos), `now` (fecha y hora), `config` (reglas) y `retry` (sí o no). Devuelve una ficha nueva con el resultado. `place` usa el mismo tipo de ficha para la prueba de nivel. `build_session` recibe fichas, `eligible` (IDs habilitados para aprender), `today` (día de estudio), `limit` (total) y `new_limit` (cupo de nuevas). Devuelve una tupla de IDs.

En la `Queue`, `pending` es la tupla de fichas aún por mostrar, `retries` guarda los reintentos y `attempts` cuenta las respuestas. Cada `Retry` guarda la etiqueta `item_id` y `after`, el número de respuestas que deben haberse completado. Cada `Entry` guarda el ID y un booleano que indica si salió de la cola de reintentos. La cola devuelve un valor nuevo cada vez que saca o registra una ficha.

## Ejercicios

En `app/exercises.py`, `EXERCISES` es el diccionario de ejercicios por clave. Cada `Exercise` tiene `types` (tipos admitidos), `ask` (función que crea una pregunta) y `evaluate` (función que la corrige). La `Question` contiene `prompt` y `correct` (texto visible y solución), `choices` (tupla de opciones), `accepted` (conjunto de respuestas escritas aceptadas) y `written_neighbors` (diccionario que relaciona una respuesta escrita con otro ID cuando es inequívoca). Cada `Choice` tiene una etiqueta de texto y el ID que la origina. `Evaluation.correct` es un booleano y `answered_id` es el ID confundido o `None`.

## Interfaz, coordinación y almacenamiento

En `app/study.py`, `Study` guarda el catálogo, el almacén SQLite, la configuración, el reloj y un generador de azar. `active` apunta a la sesión actual y `lock` permite que una sola petición la cambie a la vez. `Session.seen` es un conjunto de IDs ya contestados. `mistakes` cuenta errores por ID. `correct` cuenta aciertos e `introduced` cuenta tarjetas nuevas. `Turn` combina la ficha, el ejercicio y su pregunta. Su `token` es un texto único por intento. `started` es el valor del cronómetro al mostrar la pregunta y `result` guarda el resultado para una petición repetida.

En `app/store.py`, el almacén guarda `path` (ruta de SQLite) y `config` (reglas de copia y valores iniciales). `Review` contiene el ID, la fecha y hora `ts`, el día de estudio `study_date`, el ejercicio, el resultado, los milisegundos, el texto de respuesta y el indicador `introduced`. Cada nota queda guardada con su ficha y, cuando corresponde, su confusión. `settings` guarda pares de clave y valor. SQLite guarda la versión usando `user_version` y la exportación la incluye como `schema_version`.

`app/server.py` conecta la interfaz con `Study` usando rutas HTTP en loopback. En `app/static/app.js`, `screen` es el objeto que se pinta en la sesión, `busy` indica si hay una petición en curso y `revision` distingue una navegación actual de una respuesta tardía. El HTML aporta la navegación y el CSS el aspecto, incluido el tema del sistema.

## Reloj y números editables

En `app/clock.py`, `now()` devuelve una fecha y hora local. `timer()` devuelve un número de segundos para medir una respuesta. `days_ahead` suma días a la fecha que usa el calendario de estudio. En las pruebas, un reloj falso permite cambiar ambos valores. En `app/config.py`, cada campo de `Config` indica qué número lee de `config.json`. La lista `intervals_days` asocia cada posición con los días de ese cajón.
