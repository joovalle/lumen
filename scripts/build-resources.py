"""Catálogo de recursos de e-Sword para la pantalla «Recursos» de Lumen.

Une el índice que crea tools/descargar-recursos (indice.csv) con la
clasificación de derechos (derechos.csv) y escribe src/data/resources.json.

Solo las obras libres o compartidas gratis por su autor llevan enlace de
descarga. Las que tienen derechos de autor se listan sin enlace.

Uso:
  python3 scripts/build-resources.py recursos/indice.csv tools/descargar-recursos/derechos.csv
"""
import csv
import json
import re
import sys
import unicodedata
from pathlib import Path

KIND = {'.bblx': 'bible', '.bbli': 'bible', '.cmtx': 'commentary', '.cmti': 'commentary',
        '.dctx': 'dictionary', '.dcti': 'dictionary', '.refx': 'book', '.refi': 'book',
        '.lexx': 'lexicon', '.lexi': 'lexicon'}
ORDER = ['bible', 'commentary', 'dictionary', 'book', 'lexicon']
RIGHTS = {'Libre': 'free', 'Pedir permiso': 'author', 'Con derechos': 'rights', 'Revisar': 'unknown'}
SMALL = set('a al ante con como de del e el en entre la las lo los o para por que sin sobre su sus tras u un una y'.split())


def plain(s: str) -> str:
    return ''.join(c for c in unicodedata.normalize('NFD', s.lower()) if unicodedata.category(c) != 'Mn')


def title(page: str, file: str) -> str:
    """El nombre de la página (con tildes, en mayúsculas) con la forma de escribir del archivo."""
    if not page.strip():
        return file
    casing = {plain(w): w for w in file.split()}
    up = lambda p: re.sub(r'^([¿¡"«(]*)(.)', lambda m: m.group(1) + m.group(2).upper(), p)
    cap = lambda p: up(p.lower())
    out = []
    for n, w in enumerate(page.split()):
        start = n == 0 or out[-1] in ('-', '–')  # inicio del título o tras « - »
        f = casing.get(plain(w))
        if f and len(f) == len(w):
            w2 = ''.join(c.upper() if fc.isupper() else c for c, fc in zip(w.lower(), f))
            out.append(up(w2) if start else w2)
        elif not start and w.lower() in SMALL:
            out.append(w.lower())
        elif not re.search(r'[a-záéíóúñü]', w) and (len(w) <= 3 or '.' in w or re.fullmatch(r'[IVXLC]+', w)):
            out.append(w)  # siglas: NT, AT, A.T., II
        else:
            out.append('-'.join(cap(p) for p in w.split('-')))
    return ' '.join(out)


# Los motivos de derechos.csv están escritos para quien publica; aquí se dicen para quien lee.
PARA_LECTORES = {
    'El autor es antiguo, pero la traducción al español puede ser moderna y tener derechos: averigua quién la hizo.':
        'El autor es antiguo, pero no sabemos si esta traducción al español es libre.',
    'No identifiqué al autor o la editorial: trátalo como con derechos hasta averiguarlo.':
        'No pudimos identificar al autor ni a la editorial.',
    'Tiene derechos de autor (Librería Editrice Vaticana): se puede citar, pero publicar el texto completo requiere permiso.':
        'Tiene derechos de autor (Librería Editrice Vaticana).',
    'Material de predicadores de iglesias de Cristo que suele compartirse gratis; pide permiso al autor.':
        'Material de predicadores de iglesias de Cristo que se comparte gratis.',
    'Autor clásico de los Hermanos; la traducción suele ser de SEDIN (Santiago Escuain), que permite copiar sin fines de lucro citando la fuente. Revisa sus condiciones.':
        'Autor clásico de los Hermanos; la traducción suele ser de SEDIN, que permite copiarla sin fines de lucro citando la fuente.',
    'Artículo de Probe Ministries: permiten copiarlo sin fines de lucro; revisa sus condiciones.':
        'Artículo de Probe Ministries, que permite copiarlo sin fines de lucro.',
    'Revisión moderna de la Reina-Valera: averigua quién la publica.': 'Revisión moderna de la Reina-Valera; no sabemos quién la publica.',
    'El texto griego es antiguo, pero la traducción interlineal al español es de alguien: averigua quién.':
        'El texto griego es antiguo, pero no sabemos quién hizo la traducción interlineal al español.',
    'Depende de la edición del texto: averigua cuál es.': 'Depende de la edición del texto, que no pudimos confirmar.',
    'Es una revisión moderna aunque diga «1602»: averigua su licencia.': 'Es una revisión moderna aunque diga «1602»; no pudimos confirmar su licencia.',
    'La Vulgata Clementina es libre; la Nova Vulgata no. Averigua cuál es.': 'La Vulgata Clementina es libre; la Nova Vulgata no. No pudimos confirmar cuál es.',
    'Artículo de bible.org: permite usarlo sin fines de lucro citando la fuente; revisa sus condiciones.':
        'Artículo de bible.org, que permite usarlo sin fines de lucro citando la fuente.',
}


def para_lectores(motivo: str) -> str:
    motivo = PARA_LECTORES.get(motivo, motivo)
    motivo = re.sub(r'; (pide permiso|revisa sus condiciones)[^.]*\.', '.', motivo)
    return re.sub(r' \(([^)]*) u otra editorial\)', '', motivo)  # editorial no confirmada


def lumen(estado: str, kind: str) -> str:
    if estado.startswith('No: protegido'):
        return 'locked'
    if kind == 'lexicon':
        return 'no'
    return 'yes'  # Biblias, comentarios, diccionarios y libros (.refi) se abren en Lumen


def main() -> None:
    indice, derechos = Path(sys.argv[1]), Path(sys.argv[2])
    with open(derechos, encoding='utf-8-sig', newline='') as f:
        der = {r['archivo'].lower(): (r['derechos'], r['motivo']) for r in csv.DictReader(f)}
    items, seen = [], set()
    with open(indice, encoding='utf-8-sig', newline='') as f:
        for r in csv.DictReader(f):
            archivo = r['archivo']
            ext = Path(archivo).suffix.lower()
            kind = KIND.get(ext)
            if not kind or r['estado'].startswith('Error') or archivo.lower() in seen:
                continue  # paquetes .rar, el instalador, errores y repetidos
            seen.add(archivo.lower())
            categoria, motivo = der.get(archivo.lower(), ('Revisar', ''))
            rights = RIGHTS.get(categoria, 'unknown')
            item = {
                't': title(r['nombre_en_pagina'], Path(archivo).stem.strip()),
                'k': kind, 'x': ext, 'mb': round(float(r['tamano_mb'] or 0), 1),
                'l': lumen(r['compatible_con_lumen'], kind), 'r': rights, 'why': para_lectores(motivo),
            }
            if rights in ('free', 'author'):
                item['url'] = r['enlace_original']
            items.append(item)
    # Por tipo; dentro de cada tipo, primero lo que se puede descargar
    items.sort(key=lambda i: (ORDER.index(i['k']), 'url' not in i, plain(i['t'])))
    out = Path(__file__).resolve().parent.parent / 'src' / 'data' / 'resources.json'
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps({'source': 'Publicaciones JBS', 'items': items}, ensure_ascii=False, separators=(',', ':')), encoding='utf-8')
    counts = {k: sum(1 for i in items if i['r'] == k) for k in RIGHTS.values()}
    print(f'{len(items)} obras → {out} ({out.stat().st_size // 1024} KB)', counts)


if __name__ == '__main__':
    main()
