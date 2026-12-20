#!/usr/bin/env python3
"""Comprueba los JSON de Genki sin abrir los escaneos."""

import argparse
from collections import Counter
import json
from pathlib import Path
import re

# Lección: cantidad de vocabulario, caracteres del índice y número de patrones.
REFERENCIA = {
    1: (148, "", 5),
    2: (102, "", 8),
    3: (56, "一二三四五六七八九十百千万円時", 8),
    4: (62, "日本人月火水木金土曜上下中半", 8),
    5: (52, "山川元気天私今田女男見行食飲", 6),
    6: (47, "東西南北口出右左分先生大学外国", 7),
    7: (56, "京子小会社父母高校毎語文帰入", 6),
    8: (56, "員新聞作仕事電車休言読思次何", 8),
    9: (55, "午後前名白雨書友間家話少古知来", 7),
    10: (56, "住正年売買町長道雪立自夜朝持", 7),
    11: (62, "手紙好近明病院映画歌市所勉強有旅", 4),
    12: (53, "昔々神早起牛使働連別度赤青色", 6),
    13: (56, "物鳥料理特安飯肉悪体同着空港昼海", 6),
    14: (52, "彼代留族親切英店去急乗当音楽医者", 5),
    15: (53, "死意味注夏魚寺広足転借走場建地通", 4),
    16: (52, "供世界全部始週考開屋方運動教室以", 5),
    17: (58, "野習主歳集発表品真字活結婚歩", 6),
    18: (55, "目的洋服堂力授業試験貸図館終宿題", 6),
    19: (51, "春秋冬花様不姉兄漢卒工研究質問多", 5),
    20: (54, "皿声茶止枚両無払心笑絶対痛最続", 6),
    21: (55, "信経台風犬重初若送幸計遅配弟妹", 5),
    22: (56, "記銀回夕黒用末待残駅番説案内忘守", 6),
    23: (47, "顔悲怒違変比情感調査果化横相答", 6),
}
# Confirmado en la tabla de lectura y escritura de la edición española.
KANJI_L17_EDICION = "野習主歳集発表品写真字活結婚歩"
KANJI = r"々\u3400-\u4DBF\u4E00-\u9FFF\U00020000-\U0002EBEF"
KANA = r"\u3041-\u3096\u30A1-\u30FAーゝゞヽヾ"
SIGNS = " 　、。！？・「」『』（）／…"
JP_LETTER = re.compile(f"[{KANJI}{KANA}]")
JP_READING = re.compile(f"[{KANA}{SIGNS}]+")
JP_CHAR = re.compile(f"[{KANJI}{KANA}{SIGNS}]")
FIELDS = {
    "vocab": ("jp", "reading", "es", "pos"),
    "kanji": ("char", "meaning_es"),
    "grammar": ("title", "pattern", "summary_es"),
}


def readable(value):
    return isinstance(value, str) and bool(value.strip())


def text_fields(row, fields, path, errors):
    for field in fields:
        if not readable(row.get(field)):
            errors.append(f"{path}.{field}: falta texto.")


def japanese_fields(row, path, errors):
    jp = row.get("jp")
    if readable(jp):
        invalid = sorted({f"U+{ord(char):04X}" for char in jp if not JP_CHAR.fullmatch(char)})
        if invalid:
            errors.append(f"{path}.jp: caracteres no japoneses ({', '.join(invalid)}).")
        if not JP_LETTER.search(jp):
            errors.append(f"{path}.jp: requiere kana o kanji.")
    reading = row.get("reading")
    if readable(reading) and not JP_READING.fullmatch(reading):
        errors.append(f"{path}.reading: requiere kana.")


def examples(row, section, path, errors):
    items = row.get("examples")
    if not isinstance(items, list) or not items:
        errors.append(f"{path}.examples: se requiere al menos un ejemplo.")
        return
    if section == "grammar" and len(items) > 2:
        errors.append(f"{path}.examples: máximo dos ejemplos de gramática.")
    for index, example in enumerate(items, 1):
        label = f"{path}.examples[{index}]"
        if not isinstance(example, dict):
            errors.append(f"{label}: se esperaba un objeto.")
            continue
        text_fields(example, ("jp", "reading", "es"), label, errors)
        japanese_fields(example, label, errors)


def kanji_readings(row, path, errors):
    for field in ("on", "kun"):
        readings = row.get(field)
        if not isinstance(readings, list) or any(
            not readable(value) or not JP_READING.fullmatch(value) for value in readings
        ):
            errors.append(f"{path}.{field}: se esperaba una lista de lecturas en kana.")
    if not row.get("on") and not row.get("kun") and row.get("char") != "々":
        errors.append(f"{path}: falta al menos una lectura.")


def check(root, lesson, ids):
    book = 1 if lesson < 13 else 2
    relative = f"genki{book}/L{lesson:02}.json"
    errors = []
    notices = []
    try:
        data = json.loads((root / relative).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        return relative, [], [f"{relative}: {error}"], notices
    if not isinstance(data, dict):
        return relative, [], [f"{relative}: se esperaba un objeto."], notices
    text_fields(data, ("title",), relative, errors)
    if data.get("book") != f"genki{book}" or data.get("lesson") != lesson:
        errors.append(f"{relative}: libro o número de lección incorrectos.")

    vocab, reference_kanji, grammar = REFERENCIA[lesson]
    edition_kanji = KANJI_L17_EDICION if lesson == 17 else reference_kanji
    counts = []
    chars = []
    for (section, fields), expected in zip(FIELDS.items(), (vocab, len(edition_kanji), grammar)):
        rows = data.get(section)
        if not isinstance(rows, list):
            counts.append(0)
            errors.append(f"{relative}.{section}: se esperaba una lista.")
            continue
        counts.append(len(rows))
        if len(rows) != expected:
            errors.append(f"{relative}.{section}: {len(rows)}/{expected} entradas.")
        for index, row in enumerate(rows, 1):
            entry_id = f"g{book}-l{lesson:02}-{section[0]}{index:03}"
            if not isinstance(row, dict):
                errors.append(f"{entry_id}: se esperaba un objeto.")
                continue
            actual_id = row.get("id")
            if readable(actual_id):
                if actual_id in ids:
                    errors.append(f"{entry_id}: ID duplicado ({actual_id}).")
                ids.add(actual_id)
            if actual_id != entry_id:
                errors.append(f"{entry_id}: ID ausente o fuera de secuencia.")
            text_fields(row, fields, entry_id, errors)
            if section == "vocab":
                japanese_fields(row, entry_id, errors)
            else:
                examples(row, section, entry_id, errors)
            if section == "kanji":
                char = row.get("char")
                if isinstance(char, str) and re.fullmatch(f"[{KANJI}]", char):
                    chars.append(char)
                else:
                    errors.append(f"{entry_id}.char: requiere un solo carácter.")
                kanji_readings(row, entry_id, errors)

    extracted = "".join(chars)
    if extracted != edition_kanji:
        errors.append(f"{relative}: los kanji o su orden difieren del índice de la edición.")
    if book == 2 and extracted != reference_kanji:
        extra = "".join((Counter(chars) - Counter(reference_kanji)).elements()) or "ninguno"
        missing = "".join((Counter(reference_kanji) - Counter(chars)).elements()) or "ninguno"
        notices.append(
            f"L{lesson:02}: {len(chars)}/{len(reference_kanji)} kanji frente a la lista facilitada. "
            f"Adicionales: {extra}. Faltantes: {missing}."
        )
    return relative, counts, errors, notices


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("leccion", metavar="N", type=int, nargs="*", help="lecciones 1 a 23; por defecto, todas")
    args = parser.parse_args()
    lessons = list(dict.fromkeys(args.leccion)) or list(REFERENCIA)
    if any(lesson not in REFERENCIA for lesson in lessons):
        parser.error("las lecciones disponibles van de 1 a 23.")
    root = Path(__file__).resolve().parent
    ids = set()
    errors = []
    notices = []
    print("Archivo | Vocabulario | Kanji | Gramática")
    for lesson in lessons:
        filename, counts, lesson_errors, lesson_notices = check(root, lesson, ids)
        print(" | ".join([filename, *map(str, counts)]))
        errors.extend(lesson_errors)
        notices.extend(lesson_notices)
    for notice in notices:
        print(f"AVISO: {notice}")
    for error in errors:
        print(f"ERROR: {error}")
    lesson_label = "lección" if len(lessons) == 1 else "lecciones"
    error_label = "error" if len(errors) == 1 else "errores"
    notice_label = "aviso" if len(notices) == 1 else "avisos"
    print(f"{len(lessons)} {lesson_label}, {len(errors)} {error_label}, {len(notices)} {notice_label}.")
    return bool(errors)


if __name__ == "__main__":
    raise SystemExit(main())
