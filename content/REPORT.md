# Informe de validación — Fase 0.5

**23 lecciones verificadas.** 1394 entradas de vocabulario, 317 entradas de kanji y 140 patrones de gramática. El chequeo terminó con 0 errores y 1 aviso.

| Genki I | Vocab. | Kanji | Gram. | Genki II | Vocab. | Kanji | Gram. |
|---|---:|---:|---:|---|---:|---:|---:|
| L01 | 148 | 0 | 5 | L13 | 56 | 16 | 6 |
| L02 | 102 | 0 | 8 | L14 | 52 | 16 | 5 |
| L03 | 56 | 15 | 8 | L15 | 53 | 16 | 4 |
| L04 | 62 | 14 | 8 | L16 | 52 | 16 | 5 |
| L05 | 52 | 14 | 6 | L17 | 58 | 15 | 6 |
| L06 | 47 | 15 | 7 | L18 | 55 | 16 | 6 |
| L07 | 56 | 14 | 6 | L19 | 51 | 16 | 5 |
| L08 | 56 | 14 | 8 | L20 | 54 | 15 | 6 |
| L09 | 55 | 15 | 7 | L21 | 55 | 15 | 5 |
| L10 | 56 | 14 | 7 | L22 | 56 | 16 | 6 |
| L11 | 62 | 16 | 4 | L23 | 47 | 15 | 6 |
| L12 | 53 | 14 | 6 | — | — | — | — |

- **L01 y L02.** L01 contiene 49 entradas con `"section": "intro"` (20 expresiones y 29 números). Se añadieron la hora y los teléfonos en L01 y los números para precios en L02. Ambas lecciones usan kana y tienen `kanji: []`.
- **Kanji de Genki II.** L17 contiene **15 frente a 14**, incluido **写**, que figura en la tabla de la edición española. Los otros 10 conjuntos coinciden.

| Silabario | Base | Dakuten | Handakuten | Yōon | Yōon sonoro | Extendido | Total |
|---|---:|---:|---:|---:|---:|---:|---:|
| Hiragana | 46 | 20 | 5 | 21 | 12 | 0 | 104 |
| Katakana | 46 | 20 | 5 | 21 | 12 | 33 | 137 |

- **Kana.** Los 104 iniciales de cada silabario eran 46 básicos, 25 con dakuten o handakuten y 33 yōon, incluidos los 12 sonoros. Se incorporaron 33 formas extendidas de katakana de la tabla de Genki. Hay 0 grafías duplicadas.
- **Git.** Se creó `.gitignore` para los PDF, `data/`, las cachés de Python y los entornos virtuales. El commit inicial queda pendiente porque `git init` falló al escribir en `.git/`, montado en solo lectura.
