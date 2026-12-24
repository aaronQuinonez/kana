# Kana

Aplicación local de repaso de hiragana, katakana y vocabulario de 23 lecciones. FastAPI escucha únicamente en `127.0.0.1`. Los archivos de la interfaz y el progreso se quedan en el equipo, sin cuentas ni telemetría.

La demo de esta versión usa nombres ficticios de criaturas y un catálogo breve de kana. Los cambios duran hasta recargar la página. La aplicación local necesita el material de estudio privado en `content/`, con las dos tablas de kana y las carpetas `genki1/` y `genki2/` descritas en `content/INDEX.md`.

## Arranque

Se necesita Python **3.11 o posterior**. En Ubuntu, la instalación de Python debe incluir `venv` (paquete `python3-venv` con el Python del sistema).

1. **Ubuntu** — abre esta carpeta y ejecuta `./run.sh`. **Windows 10/11** — abre `run.bat` o ejecútalo desde la terminal.
2. El lanzador crea `.venv` si hace falta, instala las dependencias y abre [Kana en el navegador](http://127.0.0.1:8765). Para cerrar el servidor, pulsa Ctrl+C en la terminal.

El uso diario funciona sin internet. La primera instalación obtiene las dependencias del índice configurado en pip. Para instalar también sin conexión, coloca en `wheelhouse/` los wheels de `requirements.txt` y sus dependencias transitivas, preparados para tu sistema y versión de Python. El lanzador usará ese directorio sin consultar el índice. Este proyecto se entrega sin wheels empaquetados.

## Cómo estudiar

- **Prueba de nivel.** Puedes saltarla y empezar desde cero. Evalúa 92 kana básicos. Si cierras la sesión antes de acabar, en el próximo intento se muestran los que quedaron pendientes.
- **Sesión de hoy.** Empieza por los repasos vencidos más antiguos de ambos tipos. Las plazas libres alternan kana y palabras, con cupos diarios iniciales de 5 y 8 respectivamente. Si se acumulan repasos, puedes hacer una sesión solo de repaso. Las respuestas se guardan al contestar.
- **Práctica libre.** Puedes elegir grupos bloqueados o trabajar los pares de Mis confusiones. Los aciertos lentos en tarjetas del cajón 0 conservan el cajón y programan un repaso. Si quedan pocas preguntas, una tarjeta fallada se muestra al final aunque no haya tres más.
- **Progreso.** Las nuevas de cada silabario se abren por peldaños. Cada grupo del peldaño anterior debe alcanzar el umbral. Una vez desbloqueado, el grupo conserva el acceso. Repasas una tarjeta ya aprendida aunque cambie el dominio de su grupo.
- **Teclado.** Pulsa **1–4** en las preguntas de selección y **Enter** para enviar el texto o continuar. **Terminar** cierra la sesión y muestra el resumen.

## Fase 2 · Vocabulario

1. En **Vocabulario**, selecciona L01 y pulsa **Probar una lección**. Haz lo mismo con L02 si ya conoces esas palabras. Cada prueba elige 12 lecturas inequívocas. Puedes probar cualquier lección.
2. Un acierto en hasta 8 segundos coloca la palabra en el cajón 3. Un acierto más lento la coloca en el 2. Un error o «No sé» cuenta como fallo y deja la palabra nueva. Cada respuesta se registra al contestar. Con al menos 11 aciertos de 12, las demás palabras nuevas de esa lección pasan al cajón 2. Si terminas antes, solo se colocan las contestadas.
3. **Sesión de hoy** empieza con L01. Cuando el 80 % de una lección alcanza el cajón 2 o superior, se abre la siguiente de forma permanente. L13 sigue a L12. En **Práctica** puedes elegir varias lecciones, incluso las bloqueadas, o filtrar solo las fichas atascadas.
4. Pulsa una palabra para añadirle una nota. En **Mis palabras** puedes crear, editar y borrar tus fichas. La lectura en kana y el significado son obligatorios. La forma original es opcional, se escribe oculta y se conserva al editar si dejas el campo vacío. La nota se muestra durante la presentación y la corrección.
5. En **Progreso** verás los totales dominados, las barras de las lecciones, las palabras más falladas y las fichas atascadas. Pulsa **Practicar atascadas** para repasarlas. El umbral inicial es de 4 fallos acumulados.

Las tarjetas muestran la lectura en kana, el significado, la categoría y la lección. V1 pide elegir el significado, V2 pide elegir la lectura y V3 pide escribirla en rōmaji. Las lecturas compartidas se practican con V2 o V3. Se aceptan variantes como `shi/si`, `tsu/tu`, `n/nn` y `ou/oo/ō`.

## Ajustes y datos

Los números de estudio parten de [config.json](config.json). Ajustes permite cambiar los dos cupos, el tamaño de sesión y el umbral de atascadas. El día de estudio empieza a las 04:00 por defecto.

El progreso vive en `data/progress.db`. Al abrir por primera vez una base de la Fase 1, Kana crea y comprueba una copia SQLite `data/backups/antes-v2-*.db` y luego migra la base a la versión 2. Si falla la copia, se cancela la migración. Guarda esa copia aparte de las copias semanales.

Desde Ajustes puedes exportar en JSON e importar copias de las versiones 1 y 2. Importar sustituye el progreso, las palabras propias, las notas y los ajustes tras confirmar. Una copia de la Fase 1 restaura los kana y deja nuevo el vocabulario. Reiniciar borra también las palabras propias y las notas. El servidor crea un JSON en `data/backups/` al arrancar o al comprobar que toca la copia semanal. Conserva las cuatro más recientes.

Para simular días con un progreso separado, usa `./run.sh --days-ahead 8 --data-dir data/simulacion` en Ubuntu o `run.bat --days-ahead 8 --data-dir data/simulacion` en Windows. También puedes pasar `--port` o `--no-browser`.

## Dependencias directas

- **FastAPI** sirve las pantallas y gestiona las rutas de la API local.
- **Pydantic** valida los datos que envían los formularios al servidor.
- **Uvicorn** ejecuta el servidor HTTP en loopback.

La interfaz usa HTML, CSS y JavaScript del navegador. SQLite, la creación del entorno virtual y las pruebas usan la biblioteca estándar de Python.

## Pruebas y código

Tras el primer arranque, ejecuta `.venv/bin/python -m unittest discover -s tests` en Ubuntu o `.venv\Scripts\python.exe -m unittest discover -s tests` en Windows. La prueba de humo abre un puerto local temporal y usa una base separada.

Consulta [la guía del código](docs/CODIGO.md) para ver cómo se relacionan las cinco capas y [el registro de desarrollo](docs/PROGRESS-DEV.md) para los resultados de verificación.
