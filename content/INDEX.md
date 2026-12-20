# Índice del material de Genki

Lee solo el JSON de la lección que estés usando. Para practicar escritura de L01–L02, consulta también `kana.json`.

| Genki I | Tamaño aprox. | Genki II | Tamaño aprox. |
|---|---:|---|---:|
| `genki1/L01.json` | 21 KiB | `genki2/L13.json` | 12 KiB |
| `genki1/L02.json` | 15 KiB | `genki2/L14.json` | 11 KiB |
| `genki1/L03.json` | 12 KiB | `genki2/L15.json` | 11 KiB |
| `genki1/L04.json` | 12 KiB | `genki2/L16.json` | 11 KiB |
| `genki1/L05.json` | 11 KiB | `genki2/L17.json` | 12 KiB |
| `genki1/L06.json` | 11 KiB | `genki2/L18.json` | 12 KiB |
| `genki1/L07.json` | 11 KiB | `genki2/L19.json` | 12 KiB |
| `genki1/L08.json` | 12 KiB | `genki2/L20.json` | 12 KiB |
| `genki1/L09.json` | 11 KiB | `genki2/L21.json` | 11 KiB |
| `genki1/L10.json` | 12 KiB | `genki2/L22.json` | 12 KiB |
| `genki1/L11.json` | 12 KiB | `genki2/L23.json` | 11 KiB |
| `genki1/L12.json` | 11 KiB | — | — |

Cada JSON contiene el vocabulario y los patrones de conversación y gramática, incluidos los recuadros adjuntos a la lista principal. Desde L03 también incluye kanji de 読み書き編. En L01, `section: "intro"` identifica los saludos y los números introductorios.

| Archivo en `content/` | Contenido | Tamaño aprox. |
|---|---|---:|
| `kana.json` | Hiragana y katakana con rōmaji y grupo por entrada. Las formas extendidas de katakana están en `combinados` con `group: "extended"`. | 14 KiB |
| `kana-confusables.json` | Grupos de grafías parecidas para la práctica de kana. | <1 KiB |
| `workbook-map.md` | Tipos de ejercicio de los dos cuadernos, por lección. | 3 KiB |
| `PROGRESS.md` | Estado de cada lección y cierre de las fases. | 2 KiB |
| `REPORT.md` | Conteos, grupos de kana y diferencia frente a la lista de kanji. | 2 KiB |
| `check_genki.py` | Validación de los JSON a partir de los conteos e índices. | 8 KiB |
| `INDEX.md` | Este mapa. | 2 KiB |

Desde la raíz, ejecuta `python3 content/check_genki.py 1` para comprobar L01. Omite el número para revisar las 23 lecciones.
