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

## Fase 2 · De la lección a la ficha

En `app/vocabulary.py`, `load_vocabulary` recorre L01–L23. Imagina un índice de biblioteca. `seen` guarda cada pareja de forma y lectura. `items` conserva la ficha de la primera aparición, con el ID original. La ordenación estable coloca primero las entradas con `section` igual a `intro` y conserva el orden del libro dentro de cada bloque. De 1.394 entradas quedan 1.365 fichas y 29 repeticiones.

| Campo | Qué guarda |
|---|---|
| `id`, `tipo` | La etiqueta permanente y la familia de ejercicios. Los IDs propios empiezan por `u-`. |
| `jp`, `reading`, `es` | Forma original privada, lectura visible en kana y significado en español. `public_word` selecciona los campos destinados a la pantalla. |
| `pos`, `label` | Valor del catálogo y etiqueta para leer en pantalla. Una ficha propia puede dejar la categoría vacía. |
| `lesson`, `note` | Número de lección y pista personal. El 0 identifica Mis palabras. |
| `book`, `own` | Diccionario de fichas del libro y filas propias guardadas en SQLite. |
| `lessons`, `by_pos` | Dos índices de las mismas fichas, por lección y por categoría. |
| `readings`, `homophones` | Recuento de lecturas y conjunto de lecturas compartidas. |

Hay 36 lecturas completas repetidas en 72 tarjetas. Al separar las variantes indicadas con «／» aparecen 37 lecturas compartidas en 74 tarjetas. El segundo recuento decide la exclusión de V1 y de las pruebas rápidas. Añadir o editar una palabra vuelve a calcular los índices.

### Las 16 categorías encontradas

| Valor de `pos` | Etiqueta | Valor de `pos` | Etiqueta |
|---|---|---|---|
| sustantivo | Sustantivo | verbo godan | Verbo de grupo 1 (godan) |
| verbo ichidan | Verbo de grupo 2 (ichidan) | verbo irregular | Verbo irregular |
| adjetivo i | Adjetivo en i | adjetivo na | Adjetivo en na |
| adverbio | Adverbio | expresión | Expresión |
| numeral | Numeral | contador | Contador |
| pronombre | Pronombre | sufijo | Sufijo |
| partícula | Partícula | determinante | Determinante |
| conjunción | Conjunción | interjección | Interjección |

### Motor y ejercicios

En `mixed_session`, `pools` es una lista de bandejas. Cada una aporta `ids` en orden y un cupo restante `quota`. `known` permite consultar las fichas estudiadas. `reviews` ocupa primero las plazas por vencimiento. `streams` limita las nuevas de cada bandeja y `alternating` toma una por turno hasta llenar `limit`. El motor solo recibe identificadores, fechas y números. `Study.plan` resta las introducciones de hoy de cada cupo y coloca las palabras propias antes de las nuevas del libro. `build_session` conserva la interfaz anterior para una sola lista.

En `app/exercises.py`, `vocab_question` elige V1 para una nueva, V1 o V2 para los cajones 1–2 y V2 o V3 desde el 3. Ante una lectura ambigua elige V2 en los cajones iniciales. `word_choices` mezcla la categoría y después ordena por distancia a la lección. `meanings` y `readings` impiden repetir significados o lecturas. Si las lecciones contiguas resultan insuficientes, se amplía el radio lo mínimo posible. Solo existe una interjección. En ese caso y con categorías propias insuficientes se usa V3. La prueba rápida exige cuatro opciones válidas con los valores predeterminados.

Para V3, `spellings` separa la lectura en recorridos `paths`, uno por alternativa. Cada recorrido contiene sílabas `tokens` con las grafías aceptadas por la Fase 1. `double` recuerda una っ pendiente. `vowel` identifica la vocal que puede alargarse. `evaluate_spelling` normaliza la respuesta y avanza por las posiciones `positions` compatibles. El acierto requiere consumir todo el texto. Así se evitan listas enormes de combinaciones.

### Reloj, prueba y desbloqueo

| Nombre | Función |
|---|---|
| `new_per_day`, `new_per_day_vocab` | Cupos iniciales de 5 kana y 8 palabras. |
| `fast_ms`, `vocab_fast_ms` | Límites de 6.000 y 8.000 ms. El cronómetro comienza al presentar la pregunta. Los reintentos usan la misma cola de la Fase 1. |
| `quiz_size`, `quiz_pass` | Tamaño de la muestra y mínimo de aciertos para colocar las palabras restantes, inicialmente 12 y 11. |
| `quiz_fast_box`, `quiz_slow_box` | Destino del acierto rápido y del lento, inicialmente 3 y 2. `assign_box` calcula la fecha de repaso. |
| `seen`, `inferred` | IDs contestados y número de palabras adicionales colocadas al completar la prueba. Al fallar, la ficha queda nueva con un fallo más. Las colocaciones por inferencia afectan solo a palabras aún nuevas. |
| `unlock_min_box`, `unlock_percent` | Cajón mínimo y porcentaje requerido. `passed` cuenta las fichas que llegan al mínimo. Se compara el valor exacto antes de redondear la barra. |
| `earned`, `unlocked_lesson` | Última lección alcanzada durante el cálculo y valor permanente. La cadena va de L01 a L23 y pasa por L12 antes de L13. |
| `vocab_visited`, `stuck_threshold` | Indicador de primera visita y umbral de fallos acumulados `lapses`, inicialmente 4. |

### SQLite y pantallas

`Store` reserva la escritura con `BEGIN IMMEDIATE`. Para la versión 1, `backup_before_migration` copia SQLite desde una conexión de lectura, verifica la integridad y mueve el archivo temporal a `backups/antes-v2-*.db`. Después añade `item_type` a `items_state`, marca las fichas anteriores como kana y crea `words` y `notes`. Solo confirma la versión 2 con todos los cambios completos. La rotación semanal gestiona los JSON por separado.

`record` escribe la respuesta, las fichas inferidas y el desbloqueo en una misma transacción. El historial cuenta las nuevas por día y tipo. Las pruebas de nivel quedan fuera de los cupos. `restore` completa los ajustes de las copias v1, valida los identificadores y reemplaza los datos en una transacción. `reload_words` reconstruye el catálogo y cierra la sesión anterior tras importar, reiniciar o modificar palabras. Borrar una palabra propia borra su historial y su nota.

En `app/server.py`, `/api/vocabulary?lesson=N` devuelve la lista visible. `/api/words` crea fichas, `/api/words/{key}` permite editar o borrar y `/api/notes/{key}` guarda notas. En `app/static/app.js`, `chosenLesson` recuerda la selección, `wordForm` edita una ficha o nota y `reveal` pinta la corrección. `kind`, `lessons` y `stuck` son el tipo, las lecciones elegidas y el filtro de atascadas. Los modos `quiz` y `stuck` reutilizan el circuito normal de sesiones.

La demo usa `demo/api.js`, con un modelo en memoria, dos lecciones inventadas y opciones simuladas. El catálogo privado, la migración y el motor de repetición se usan en la aplicación local. La configuración de Pages excluye el material de estudio del sitio generado. El seguimiento de archivos en Git y su historial se gestionan aparte.
