#!/usr/bin/env python3
"""
Descarga ordenada de los módulos de e-Sword enlazados en una página
(por ejemplo, un sitio de Google Sites con enlaces a MediaFire).

Qué hace:
  1. Lee la página (y sus subpáginas del mismo sitio) y reúne los enlaces de
     MediaFire con el nombre que tienen en la página y la sección donde están.
  2. Descarga cada archivo a una carpeta por sección. Si se interrumpe, al
     volver a ejecutarlo continúa donde quedó (no repite lo ya descargado).
  3. Escribe «indice.csv» (para Excel) e «indice.html» (para revisar en el
     navegador) con todo lo encontrado. Para saber si Lumen puede leer cada
     módulo, lo abre igual que Lumen (no se guía solo por la extensión).

Si la página no tiene secciones, ordena los archivos por tipo (Biblias,
Comentarios, Diccionarios…). Al volver a ejecutarlo, reordena lo que ya estaba
descargado sin bajarlo de nuevo.

Uso (Windows: «py» en lugar de «python3»):
  python3 descargar_recursos.py                      # página de Publicaciones JBS
  python3 descargar_recursos.py URL_DE_LA_PAGINA
  python3 descargar_recursos.py --solo-listar        # solo el índice, sin descargar
  python3 descargar_recursos.py --descomprimir       # además abre los .zip

Solo usa la biblioteca estándar de Python 3.8 o superior.
"""
from __future__ import annotations

import argparse
import base64
import csv
import html
import json
import os
import re
import sqlite3
import sys
import time
import urllib.error
import urllib.parse
import urllib.request
import zipfile
from dataclasses import dataclass
from html.parser import HTMLParser
from pathlib import Path

PAGINA_POR_DEFECTO = 'https://sites.google.com/view/publicaciones-jbs/e-sword'
AGENTE = ('Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 '
          '(KHTML, like Gecko) Chrome/124.0 Safari/537.36')

# Extensiones de e-Sword y lo que significan para Lumen.
# «x» = e-Sword 9–10 (texto RTF); «i» = e-Sword 11+, HD y X (texto HTML).
TIPOS = {
    '.bblx': ('Biblia', True), '.bbli': ('Biblia', True),
    '.cmtx': ('Comentario', True), '.cmti': ('Comentario', True),
    '.dctx': ('Diccionario', True), '.dcti': ('Diccionario', True),
    '.refx': ('Libro de referencia', True), '.refi': ('Libro de referencia', True),
    '.topx': ('Temas', False), '.topi': ('Temas', False), '.devx': ('Devocional', False), '.devi': ('Devocional', False),
    '.mapx': ('Mapas', False), '.harx': ('Armonía', False), '.hari': ('Armonía', False),
    '.lexx': ('Léxico', False), '.lexi': ('Léxico', False), '.prlx': ('Oraciones', False),
    '.bbl': ('Biblia (formato antiguo)', False), '.cmt': ('Comentario (formato antiguo)', False),
    '.dct': ('Diccionario (formato antiguo)', False), '.ref': ('Libro (formato antiguo)', False),
    '.zip': ('Comprimido (.zip)', None), '.rar': ('Comprimido (.rar)', None), '.7z': ('Comprimido (.7z)', None),
    '.exe': ('Instalador de Windows', None), '.pdf': ('Documento PDF', None),
}

# Carpeta de cada tipo cuando la página no tiene secciones (en este orden en el índice)
CARPETAS = {
    'Biblia': 'Biblias', 'Comentario': 'Comentarios', 'Diccionario': 'Diccionarios',
    'Libro de referencia': 'Libros', 'Temas': 'Otros módulos', 'Devocional': 'Otros módulos', 'Mapas': 'Otros módulos',
    'Armonía': 'Otros módulos', 'Léxico': 'Otros módulos', 'Oraciones': 'Otros módulos',
    'Biblia (formato antiguo)': 'Formato antiguo de e-Sword', 'Comentario (formato antiguo)': 'Formato antiguo de e-Sword',
    'Diccionario (formato antiguo)': 'Formato antiguo de e-Sword', 'Libro (formato antiguo)': 'Formato antiguo de e-Sword',
    'Comprimido (.zip)': 'Paquetes comprimidos', 'Comprimido (.rar)': 'Paquetes comprimidos', 'Comprimido (.7z)': 'Paquetes comprimidos',
    'Instalador de Windows': 'Programa e-Sword', 'Documento PDF': 'Documentos', 'Otro': 'Otros',
}
ORDEN_CARPETAS = list(dict.fromkeys(CARPETAS.values()))
SIN_SECCION = 'Sin sección'  # carpeta que usaba la primera versión

# Resultado de revisar un archivo para Lumen
SI = 'Sí'
PROTEGIDO = 'No: protegido, solo abre en e-Sword'
NO_LEE = 'No: Lumen aún no lee este tipo'
ANTIGUO = 'No: formato antiguo (ábrelo en e-Sword 9+ para convertirlo)'
VACIO = 'No: el módulo está vacío'

# ¿Se puede volver a publicar? (lista en derechos.csv, junto a este programa)
PUBLICAR = {
    'Libre': ('libre', 'Se puede publicar (dominio público o licencia libre).'),
    'Pedir permiso': ('permiso', 'Gratis del autor o ministerio: pide permiso o revisa sus condiciones antes.'),
    'Con derechos': ('derechos', 'Tiene derechos de autor: no lo publiques.'),
    'Revisar': ('revisar', 'No se sabe: trátalo como con derechos hasta averiguarlo.'),
    'No aplica': ('na', ''),
}
SIN_REVISAR = 'Sin revisar'
OMITIDOS = 'omitidos.txt'  # archivos vacíos que se borraron: no se vuelven a descargar


# ——— Utilidades de red ———

def leer(url: str, intentos: int = 3, pausa: float = 2.0) -> str:
    """Descarga una página como texto, con reintentos."""
    ultimo: Exception | None = None
    for n in range(intentos):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': AGENTE, 'Accept-Language': 'es,en;q=0.8'})
            with urllib.request.urlopen(req, timeout=60) as r:
                datos = r.read()
                juego = r.headers.get_content_charset() or 'utf-8'
                return datos.decode(juego, errors='replace')
        except (urllib.error.URLError, TimeoutError, ConnectionError) as e:
            ultimo = e
            time.sleep(pausa * (n + 1))
    raise RuntimeError(f'No se pudo abrir {url}: {ultimo}')


def desenvolver(url: str) -> str:
    """Google Sites a veces envuelve los enlaces en google.com/url?q=…"""
    url = html.unescape(url.strip())
    p = urllib.parse.urlparse(url)
    if p.netloc.endswith('google.com') and p.path == '/url':
        q = urllib.parse.parse_qs(p.query).get('q') or urllib.parse.parse_qs(p.query).get('url')
        if q:
            return q[0]
    return url


def es_mediafire(url: str) -> bool:
    return 'mediafire.com' in urllib.parse.urlparse(url).netloc


def limpiar_nombre(texto: str, maximo: int = 80) -> str:
    """Nombre válido para carpetas y archivos en Windows, macOS y Linux."""
    texto = re.sub(r'[<>:"/\\|?*\x00-\x1f]', ' ', texto)
    texto = re.sub(r'\s+', ' ', texto).strip(' .')
    return (texto[:maximo].rstrip(' .') or 'Sin nombre')


# ——— Lectura de la página ———

@dataclass
class Enlace:
    url: str
    texto: str
    seccion: str
    pagina: str


class _Lector(HTMLParser):
    """Recorre el HTML anotando la última sección (título) y cada enlace."""

    IGNORAR = ('script', 'style', 'noscript', 'template')

    def __init__(self, base: str) -> None:
        super().__init__(convert_charrefs=True)
        self.base = base
        self.enlaces: list[Enlace] = []
        self.subpaginas: list[str] = []
        self.seccion = ''
        self._ignorar = 0
        self._titulo_tag: str | None = None
        self._titulo_prof = 0
        self._titulo: list[str] = []
        self._ancla: dict | None = None

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if tag in self.IGNORAR:
            self._ignorar += 1
            return
        if self._titulo_tag:
            if tag == self._titulo_tag:
                self._titulo_prof += 1
        elif re.fullmatch(r'h[1-6]', tag) or a.get('role') == 'heading':
            self._titulo_tag, self._titulo_prof, self._titulo = tag, 1, []
        if tag == 'a' and a.get('href'):
            self._ancla = {'href': a['href'], 'texto': [], 'extra': a.get('aria-label') or a.get('title') or ''}
        elif tag == 'img' and self._ancla is not None and a.get('alt'):
            self._ancla['extra'] = self._ancla['extra'] or a['alt']

    def handle_endtag(self, tag):
        if tag in self.IGNORAR:
            self._ignorar = max(0, self._ignorar - 1)
            return
        if self._titulo_tag and tag == self._titulo_tag:
            self._titulo_prof -= 1
            if self._titulo_prof == 0:
                texto = re.sub(r'\s+', ' ', ''.join(self._titulo)).strip()
                if texto:
                    self.seccion = texto
                self._titulo_tag = None
        if tag == 'a' and self._ancla is not None:
            texto = re.sub(r'\s+', ' ', ''.join(self._ancla['texto'])).strip() or self._ancla['extra']
            url = desenvolver(urllib.parse.urljoin(self.base, self._ancla['href']))
            self._ancla = None
            if es_mediafire(url):
                self.enlaces.append(Enlace(url, texto, self.seccion, self.base))
            elif url.startswith('http'):
                self.subpaginas.append(url)

    def handle_data(self, data):
        if self._ignorar:
            return
        if self._titulo_tag:
            self._titulo.append(data)
        if self._ancla is not None:
            self._ancla['texto'].append(data)


def leer_pagina(url: str, contenido: str) -> tuple[list[Enlace], list[str]]:
    """Enlaces de MediaFire y subpáginas encontrados en el HTML de una página."""
    lector = _Lector(url)
    lector.feed(contenido)
    return lector.enlaces, lector.subpaginas


def recorrer_sitio(inicio: str, leer_url=leer, max_paginas: int = 60, pausa: float = 1.0) -> list[Enlace]:
    """Lee la página inicial y las subpáginas que cuelgan de ella (mismo sitio)."""
    base = urllib.parse.urlparse(inicio)
    prefijo = base.path.rstrip('/')
    pendientes, vistas, enlaces = [inicio], set(), []
    vistos_urls: set[str] = set()
    while pendientes and len(vistas) < max_paginas:
        url = pendientes.pop(0).split('#')[0]
        if url in vistas:
            continue
        vistas.add(url)
        print(f'  · Leyendo {url}')
        try:
            encontrados, subpaginas = leer_pagina(url, leer_url(url))
        except RuntimeError as e:
            print(f'    ! {e}')
            continue
        for e in encontrados:
            if e.url not in vistos_urls:
                vistos_urls.add(e.url)
                enlaces.append(e)
        for s in subpaginas:
            p = urllib.parse.urlparse(s)
            if p.netloc == base.netloc and p.path.rstrip('/').startswith(prefijo) and s.split('#')[0] not in vistas:
                pendientes.append(s)
        if pendientes:
            time.sleep(pausa)
    return enlaces


# ——— MediaFire ———

def clave_carpeta(url: str) -> str | None:
    m = re.search(r'mediafire\.com/folder/([a-z0-9]+)', url, re.I)
    return m.group(1) if m else None


def enlace_directo(pagina_mediafire: str) -> str | None:
    """Saca el enlace de descarga directa de la página de un archivo de MediaFire."""
    m = re.search(r'data-scrambled-url="([^"]+)"', pagina_mediafire)
    if m:
        try:
            return base64.b64decode(m.group(1)).decode('utf-8')
        except ValueError:
            pass
    m = re.search(r'id="downloadButton"[^>]*?href="([^"]+)"', pagina_mediafire) or \
        re.search(r'href="([^"]+)"[^>]*?id="downloadButton"', pagina_mediafire) or \
        re.search(r'href="(https?://download\d*\.mediafire\.com/[^"]+)"', pagina_mediafire)
    if m and m.group(1).startswith('http'):
        return html.unescape(m.group(1))
    return None


def contenido_carpeta(clave: str, leer_url=leer, ruta: str = '') -> list[dict]:
    """Archivos de una carpeta pública de MediaFire (incluidas sus subcarpetas)."""
    api = 'https://www.mediafire.com/api/1.5/folder/get_content.php'
    archivos = []
    for tipo in ('files', 'folders'):
        trozo = 1
        while True:
            q = urllib.parse.urlencode({'folder_key': clave, 'content_type': tipo, 'chunk': trozo, 'response_format': 'json'})
            datos = json.loads(leer_url(f'{api}?{q}'))
            contenido = datos.get('response', {}).get('folder_content', {})
            if tipo == 'files':
                for f in contenido.get('files', []) or []:
                    archivos.append({
                        'nombre': f.get('filename', ''), 'tamano': int(f.get('size') or 0), 'ruta': ruta,
                        'pagina': (f.get('links') or {}).get('normal_download') or f"https://www.mediafire.com/file/{f.get('quickkey')}",
                    })
            else:
                for sub in contenido.get('folders', []) or []:
                    archivos += contenido_carpeta(sub['folderkey'], leer_url, os.path.join(ruta, limpiar_nombre(sub.get('name', ''))))
            if contenido.get('more_chunks') == 'yes':
                trozo += 1
            else:
                break
    return archivos


def nombre_desde_url(url: str) -> str:
    partes = [p for p in urllib.parse.urlparse(url).path.split('/') if p]
    for p in reversed(partes):
        if '.' in p and p.lower() != 'file':
            return urllib.parse.unquote_plus(p)  # MediaFire escribe los espacios como «+»
    return ''


def bajar(url: str, destino: Path, tamano_esperado: int = 0, intentos: int = 3) -> int:
    """Descarga un archivo a «destino» (primero a .part). Devuelve los bytes escritos."""
    destino.parent.mkdir(parents=True, exist_ok=True)
    parcial = destino.with_name(destino.name + '.part')
    for n in range(intentos):
        try:
            req = urllib.request.Request(url, headers={'User-Agent': AGENTE})
            with urllib.request.urlopen(req, timeout=120) as r, open(parcial, 'wb') as f:
                tipo = r.headers.get('Content-Type', '')
                if 'text/html' in tipo:
                    raise RuntimeError('MediaFire respondió con una página en lugar del archivo')
                escritos = 0
                while True:
                    trozo = r.read(1 << 16)
                    if not trozo:
                        break
                    f.write(trozo)
                    escritos += len(trozo)
            if tamano_esperado and escritos != tamano_esperado:
                raise RuntimeError(f'Descarga incompleta ({escritos} de {tamano_esperado} bytes)')
            os.replace(parcial, destino)
            return escritos
        except (urllib.error.URLError, TimeoutError, ConnectionError, RuntimeError) as e:
            if n == intentos - 1:
                if parcial.exists():
                    parcial.unlink()
                raise RuntimeError(str(e)) from e
            time.sleep(3 * (n + 1))
    return 0


# ——— Programa ———

def tipo_de(nombre: str) -> tuple[str, str]:
    """Tipo y compatibilidad según la extensión (cuando el archivo no está a mano)."""
    ext = Path(nombre).suffix.lower()
    etiqueta, en_lumen = TIPOS.get(ext, ('Otro', None))
    if 'antiguo' in etiqueta:
        return etiqueta, ANTIGUO
    return etiqueta, SI if en_lumen else (NO_LEE if en_lumen is False else '—')


def carpeta_de_tipo(nombre: str) -> str:
    return CARPETAS.get(tipo_de(nombre)[0], 'Otros') if nombre else SIN_SECCION


# Los mismos nombres de columnas que acepta Lumen (src/core/engine/modules.ts)
_LIBRO = ('book', 'booknumber', 'book_number')
_CAP = ('chapterbegin', 'chapter', 'chapterstart', 'fromchapter', 'chapter_begin', 'chapter_from')
_VERS = ('versebegin', 'verse', 'versestart', 'fromverse', 'verse_begin', 'verse_from')
_TEXTO = ('comments', 'comment', 'text', 'content', 'data', 'commentary')


def revisar_modulo(ruta: Path) -> str | None:
    """Abre el archivo como lo haría Lumen y dice si lo puede leer.

    Devuelve None si no es un módulo (un .rar, un .exe…).
    """
    ext = ruta.suffix.lower()
    if TIPOS.get(ext, ('', None))[1] is None and ext not in ('.sqlite', '.sqlite3', '.db', '.mybible'):
        return None
    if 'antiguo' in TIPOS.get(ext, ('',))[0]:
        return ANTIGUO
    try:
        with open(ruta, 'rb') as f:
            if f.read(16) != b'SQLite format 3\x00':
                return PROTEGIDO
        con = sqlite3.connect(ruta.resolve().as_uri() + '?mode=ro', uri=True)
    except (OSError, sqlite3.Error):
        return PROTEGIDO
    try:
        tablas = {n.lower(): n for (n,) in con.execute("SELECT name FROM sqlite_master WHERE type IN ('table','view')")}
        # Vacío de verdad: ninguna tabla, aparte de la ficha («Details»), tiene filas
        contenido = [t for k, t in tablas.items() if k not in ('details', 'info') and not k.startswith('sqlite_')]
        if not any(con.execute(f'SELECT EXISTS (SELECT 1 FROM "{t}")').fetchone()[0] for t in contenido):
            return VACIO

        def columnas(t: str) -> dict[str, str]:
            return {r[1].lower(): r[1] for r in con.execute(f'PRAGMA table_info("{t}")')}

        def legible(t: str, col: str) -> str:
            muestras = [v for (v,) in con.execute(f'SELECT "{col}" FROM "{t}" WHERE "{col}" IS NOT NULL LIMIT 25')]
            if not muestras:
                return VACIO
            return SI if all(isinstance(v, str) for v in muestras) else PROTEGIDO

        def elegir(c: dict[str, str], nombres: tuple[str, ...]) -> str | None:
            return next((c[n] for n in nombres if n in c), None)

        if 'bible' in tablas:
            c = columnas(tablas['bible'])
            if not {'book', 'chapter', 'verse', 'scripture'} <= c.keys():
                return 'No: estructura de Biblia no reconocida'
            return legible(tablas['bible'], c['scripture'])
        if any(t in tablas for t in ('versecommentary', 'chaptercommentary', 'bookcommentary', 'versecomments')):
            # Lumen usa todas las tablas que entiende: basta con que una tenga texto
            # (hay comentarios con notas solo por libro o por capítulo).
            resultados = []
            for nombre, necesita in (('versecommentary', 3), ('commentary', 3), ('versecomments', 3),
                                     ('chaptercommentary', 2), ('bookcommentary', 1)):
                if nombre not in tablas:
                    continue
                c = columnas(tablas[nombre])
                partes = [elegir(c, _LIBRO), elegir(c, _CAP), elegir(c, _VERS)][:necesita]
                texto = elegir(c, _TEXTO)
                if all(partes) and texto:
                    resultados.append(legible(tablas[nombre], texto))
            if not resultados:
                return 'No: estructura de comentario no reconocida'
            for preferido in (SI, PROTEGIDO):
                if preferido in resultados:
                    return preferido
            return resultados[0]
        if 'dictionary' in tablas:
            c = columnas(tablas['dictionary'])
            if not {'topic', 'definition'} <= c.keys():
                return 'No: estructura de diccionario no reconocida'
            return legible(tablas['dictionary'], c['definition'])
        if 'crossref' in tablas:
            return SI
        if 'reference' in tablas:  # libros (.refx, .refi): un capítulo por fila
            c = columnas(tablas['reference'])
            if not {'chapter', 'content'} <= c.keys():
                return 'No: estructura de libro no reconocida'
            return legible(tablas['reference'], c['content'])
        return NO_LEE
    except sqlite3.Error:
        return PROTEGIDO
    finally:
        con.close()


def recuperar(destino: Path, salida: Path, ruta: str, tamano: int = 0) -> bool:
    """¿Ya está descargado? También lo busca con el nombre y la carpeta que
    usaba la versión anterior («Reina+Valera.bbli» en «Sin sección») y lo mueve."""
    nombres = list(dict.fromkeys([destino.name, destino.name.replace(' ', '+')]))
    carpetas = list(dict.fromkeys([destino.parent, salida / SIN_SECCION / ruta]))
    for carpeta in carpetas:
        for n in nombres:
            c = carpeta / n
            if c.is_file() and (not tamano or c.stat().st_size == tamano):
                if c != destino:
                    destino.parent.mkdir(parents=True, exist_ok=True)
                    os.replace(c, destino)
                    abierto = c.with_suffix('')  # carpeta de un .zip ya descomprimido
                    if c.suffix.lower() == '.zip' and abierto.is_dir() and not destino.with_suffix('').exists():
                        os.replace(abierto, destino.with_suffix(''))
                return True
    return False


def cargar_derechos(archivo: Path) -> dict[str, tuple[str, str]]:
    """derechos.csv: archivo, derechos (Libre, Pedir permiso, Con derechos…), motivo."""
    if not archivo.is_file():
        return {}
    with open(archivo, encoding='utf-8-sig', newline='') as f:
        return {r['archivo'].strip().lower(): (r['derechos'].strip(), r.get('motivo', '').strip()) for r in csv.DictReader(f)}


def cargar_omitidos(salida: Path) -> set[str]:
    archivo = salida / OMITIDOS
    if not archivo.is_file():
        return set()
    return {l.strip() for l in archivo.read_text(encoding='utf-8').splitlines() if l.strip() and not l.startswith('#')}


def borrar_vacios(salida: Path, filas: list[dict], preguntar: bool, sin_preguntar: bool) -> int:
    """Borra los módulos sin contenido (si la persona acepta) y los anota en omitidos.txt."""
    vacios = [f for f in filas if f['compatible_con_lumen'] == VACIO and f.get('_destino') and Path(f['_destino']).is_file()]
    if not vacios:
        return 0
    print(f'\nHay {len(vacios)} módulo(s) vacío(s), sin ningún contenido:')
    for f in vacios:
        print(f"  · {f['_ruta']}/{f['archivo']}")
    if not sin_preguntar:
        if not preguntar:
            print('Para borrarlos, vuelve a ejecutar con --borrar-vacios.')
            return 0
        try:
            respuesta = input('¿Quieres borrarlos? Escribe s y presiona Enter (otra cosa para dejarlos): ')
        except EOFError:
            respuesta = ''
        if respuesta.strip().lower() not in ('s', 'si', 'sí'):
            print('No se borró nada.')
            return 0
    nuevo = not (salida / OMITIDOS).is_file()
    with open(salida / OMITIDOS, 'a', encoding='utf-8') as lista:
        if nuevo:
            lista.write('# Archivos vacíos que se borraron. No se vuelven a descargar.\n'
                        '# Para volver a descargar uno, borra su línea.\n')
        for f in vacios:
            Path(f['_destino']).unlink()
            lista.write(f"{f['_pagina']}\n")
            filas.remove(f)
    print(f'Se borraron {len(vacios)} módulo(s) vacío(s). Quedan anotados en {OMITIDOS} para no volver a descargarlos.')
    return len(vacios)


def main(argv: list[str] | None = None, leer_url=leer, derechos: dict[str, tuple[str, str]] | None = None) -> int:
    ap = argparse.ArgumentParser(description='Descarga ordenada de módulos de e-Sword enlazados a MediaFire.')
    ap.add_argument('pagina', nargs='?', default=PAGINA_POR_DEFECTO, help='Dirección de la página con los enlaces')
    ap.add_argument('--carpeta', default='recursos', help='Carpeta donde guardar todo (por defecto: recursos)')
    ap.add_argument('--solo-listar', action='store_true', help='Solo crea el índice; no descarga nada')
    ap.add_argument('--descomprimir', action='store_true', help='Abre los .zip descargados en su misma carpeta')
    ap.add_argument('--pausa', type=float, default=2.0, help='Segundos de espera entre descargas (por defecto 2)')
    ap.add_argument('--sin-subpaginas', action='store_true', help='Leer solo la página indicada')
    ap.add_argument('--borrar-vacios', action='store_true', help='Borra sin preguntar los módulos que no tienen contenido')
    ap.add_argument('--no-preguntar', action='store_true', help='No pregunta si borrar los módulos vacíos (no los borra)')
    args = ap.parse_args(argv)
    if derechos is None:
        derechos = cargar_derechos(Path(__file__).resolve().parent / 'derechos.csv')

    salida = Path(args.carpeta)
    salida.mkdir(parents=True, exist_ok=True)
    omitidos = cargar_omitidos(salida)
    saltados = 0
    print(f'Buscando enlaces en {args.pagina}')
    enlaces = recorrer_sitio(args.pagina, leer_url, max_paginas=1 if args.sin_subpaginas else 60, pausa=args.pausa / 2)
    print(f'Se encontraron {len(enlaces)} enlaces de MediaFire.\n')

    filas = []
    for i, e in enumerate(enlaces, 1):
        seccion = limpiar_nombre(e.seccion) if e.seccion else SIN_SECCION
        print(f'[{i}/{len(enlaces)}] {e.seccion or ""}{" — " if e.seccion else ""}{e.texto or e.url}')
        try:
            clave = clave_carpeta(e.url)
            archivos = contenido_carpeta(clave, leer_url) if clave else [{'nombre': '', 'tamano': 0, 'ruta': '', 'pagina': e.url}]
        except (RuntimeError, ValueError, KeyError) as err:
            filas.append(fila_vacia(seccion, e, f'Error: {err}'))
            print(f'    ✗ {err}')
            continue
        for a in archivos:
            if a['pagina'] in omitidos:
                saltados += 1
                print('    · Omitido: estaba vacío y se borró')
                continue
            fila = fila_vacia(seccion, e, '')
            fila['_pagina'] = a['pagina']

            def ubicar(nombre: str) -> Path | None:
                """Carpeta de la sección de la página o, si no hay, la de su tipo."""
                sec = seccion if e.seccion else carpeta_de_tipo(nombre)
                fila['seccion'] = sec
                fila['archivo'] = nombre
                fila['_ruta'] = '/'.join(x for x in (sec, a['ruta'].replace(os.sep, '/')) if x)
                return salida / sec / a['ruta'] / limpiar_nombre(nombre, 150) if nombre else None

            try:
                # El nombre suele venir en el mismo enlace: así no hace falta
                # visitar MediaFire para lo que ya está descargado.
                destino = ubicar(a['nombre'] or nombre_desde_url(a['pagina']))
                if destino is not None and recuperar(destino, salida, a['ruta'], a['tamano']):
                    fila['estado'] = 'Ya estaba descargado'
                elif args.solo_listar and destino is not None:
                    fila['estado'] = 'Listado'
                else:
                    directo = enlace_directo(leer_url(a['pagina']))
                    if not directo:
                        raise RuntimeError('No se encontró el botón de descarga (¿el archivo fue eliminado?)')
                    destino = ubicar(a['nombre'] or nombre_desde_url(directo) or limpiar_nombre(e.texto) or 'archivo')
                    if args.solo_listar:
                        fila['estado'] = 'Listado'
                        time.sleep(args.pausa / 2)
                    elif recuperar(destino, salida, a['ruta'], a['tamano']):
                        fila['estado'] = 'Ya estaba descargado'
                        time.sleep(args.pausa / 2)
                    else:
                        bajar(directo, destino, a['tamano'])
                        fila['estado'] = 'Descargado'
                        time.sleep(args.pausa)
                if args.descomprimir and destino is not None and destino.exists() and destino.suffix.lower() == '.zip':
                    with zipfile.ZipFile(destino) as z:
                        z.extractall(destino.with_suffix(''))
                    fila['estado'] += ' y descomprimido'
                fila['tipo'], fila['compatible_con_lumen'] = tipo_de(fila['archivo'])
                fila['derechos'], fila['derechos_motivo'] = derechos.get(fila['archivo'].lower(), (SIN_REVISAR, ''))
                if destino is not None and destino.is_file():
                    fila['_destino'] = str(destino)
                    fila['tamano_mb'] = f'{destino.stat().st_size / 1e6:.1f}'
                    fila['compatible_con_lumen'] = revisar_modulo(destino) or fila['compatible_con_lumen']
                elif a['tamano']:
                    fila['tamano_mb'] = f"{a['tamano'] / 1e6:.1f}"
                print(f"    ✓ {fila['archivo']} — {fila['estado']}")
            except (RuntimeError, zipfile.BadZipFile, OSError) as err:
                fila['estado'] = f'Error: {err}'
                print(f'    ✗ {err}')
            filas.append(fila)

    viejo = salida / SIN_SECCION
    if viejo.is_dir() and not any(viejo.rglob('*.*')):
        for d in sorted(viejo.rglob('*'), reverse=True):
            d.rmdir()
        viejo.rmdir()  # quedó vacía tras reordenar
    saltados += borrar_vacios(salida, filas, preguntar=sys.stdin.isatty() and not args.no_preguntar,
                              sin_preguntar=args.borrar_vacios)
    escribir_indices(salida, filas, args.pagina, saltados)
    ok = sum(1 for f in filas if not f['estado'].startswith('Error'))
    print(f'\nListo: {ok} de {len(filas)} archivos. Índice en {salida / "indice.csv"} y {salida / "indice.html"}')
    return 0 if ok == len(filas) else 1


def fila_vacia(seccion: str, e: Enlace, estado: str) -> dict:
    return {'seccion': seccion, 'nombre_en_pagina': e.texto, 'archivo': '', 'tamano_mb': '', 'tipo': '',
            'compatible_con_lumen': '', 'derechos': '', 'derechos_motivo': '', 'enlace_original': e.url,
            'estado': estado, '_ruta': seccion}


def escribir_indices(salida: Path, filas: list[dict], origen: str, omitidos: int = 0) -> None:
    campos = ['seccion', 'nombre_en_pagina', 'archivo', 'tamano_mb', 'tipo', 'compatible_con_lumen', 'derechos',
              'derechos_motivo', 'enlace_original', 'estado']
    with open(salida / 'indice.csv', 'w', newline='', encoding='utf-8-sig') as f:  # con BOM: Excel lo abre bien
        w = csv.DictWriter(f, fieldnames=campos, extrasaction='ignore')
        w.writeheader()
        w.writerows(filas)

    grupos: dict[str, list[dict]] = {}
    for f in filas:
        grupos.setdefault(f['seccion'], []).append(f)
    # Primero las secciones de la página (en su orden), luego las carpetas por tipo
    orden = {g: n for n, g in enumerate(grupos) if g not in ORDEN_CARPETAS and g != SIN_SECCION}
    orden.update({g: len(grupos) + n for n, g in enumerate(ORDEN_CARPETAS)})
    grupos = dict(sorted(grupos.items(), key=lambda kv: orden.get(kv[0], 10_000)))

    def clase_lumen(f: dict) -> str:
        c = f['compatible_con_lumen']
        return 'si' if c == SI else ('no' if c.startswith('No') else 'na')

    si = sum(1 for f in filas if clase_lumen(f) == 'si')
    no = sum(1 for f in filas if clase_lumen(f) == 'no')
    err = sum(1 for f in filas if f['estado'].startswith('Error'))
    otros = len(filas) - si - no

    def clase_pub(f: dict) -> str:
        return PUBLICAR.get(f.get('derechos', ''), ('sinrev', ''))[0] if f.get('derechos') else 'na'

    pub = {k: sum(1 for f in filas if clase_pub(f) == k) for k in ('libre', 'permiso', 'derechos', 'revisar', 'sinrev')}
    hay_derechos = any(f.get('derechos') for f in filas)
    total_gb = sum(float(f['tamano_mb'] or 0) for f in filas) / 1000
    esc = html.escape
    partes = [f"""<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Índice de recursos</title>
<style>
body{{font-family:system-ui,sans-serif;max-width:980px;margin:24px auto;padding:0 16px;color:#1e1b16;background:#fbf8f2;line-height:1.45}}
h1{{font-family:Georgia,serif;margin-bottom:4px}}h2{{margin:36px 0 8px;color:#96661c;font-size:21px}}h2 small{{color:#8f877a;font-weight:400}}
a{{color:#1d4ed8}}.origen{{color:#8f877a;font-size:14px;margin:0 0 20px}}
.resumen{{display:grid;grid-template-columns:repeat(auto-fit,minmax(170px,1fr));gap:10px}}
.dato{{background:#fff;border:1px solid #e6e0d4;border-radius:12px;padding:12px 14px}}
.dato b{{display:block;font-size:28px;font-family:Georgia,serif}}.dato span{{color:#5e574c;font-size:14px}}
.d-si b{{color:#2e7d32}}.d-no b{{color:#a15c00}}.d-err b{{color:#b03a2e}}.d-permiso b{{color:#1d5fa8}}
.resumen-titulo{{margin:18px 0 8px;font-size:15px;color:#5e574c;font-weight:650}}
.pub{{display:inline-block;font-weight:650;font-size:13px;padding:1px 8px;border-radius:999px;background:#eee}}
.pub-libre{{background:#e3f1e4;color:#1f6b25}}.pub-permiso{{background:#e3edf8;color:#1d5fa8}}
.pub-derechos{{background:#f8e4e1;color:#9c2f22}}.pub-revisar,.pub-sinrev{{background:#f7ecd9;color:#8a5300}}
td small.motivo{{display:block;margin-top:3px;line-height:1.3}}
.ayuda{{background:#fff;border:1px solid #e6e0d4;border-radius:12px;padding:12px 16px;margin:16px 0;font-size:14.5px}}
.ayuda summary{{font-weight:650;cursor:pointer}}.ayuda li{{margin:6px 0}}
.filtros{{display:flex;flex-wrap:wrap;gap:8px;margin:18px 0 0;position:sticky;top:0;background:#fbf8f2;padding:8px 0;z-index:1}}
.filtros button{{font:inherit;font-size:14px;border:1px solid #d9d1c2;background:#fff;border-radius:999px;padding:6px 14px;cursor:pointer}}
.filtros button[aria-pressed=true]{{background:#96661c;border-color:#96661c;color:#fff}}
table{{width:100%;border-collapse:collapse;font-size:14px;background:#fff;table-layout:fixed}}
td:first-child{{overflow-wrap:anywhere}}
td,th{{text-align:left;padding:7px 9px;border-bottom:1px solid #e6e0d4;vertical-align:top}}th{{font-size:13px;color:#5e574c}}
.err{{color:#b03a2e}}.si{{color:#2e7d32;font-weight:650}}.no{{color:#a15c00}}small{{color:#8f877a}}
.oculto{{display:none}}
@media (max-width:720px){{
  table,tbody,tr,td{{display:block;width:auto}}
  colgroup,tr:first-child{{display:none}}
  tr{{padding:10px 6px;border-bottom:1px solid #e6e0d4}}
  td{{border:0;padding:2px 4px}}
  td:nth-child(2),td:nth-child(3){{display:inline-block;color:#8f877a;font-size:13px}}
  td:nth-child(3):after{{content:' MB'}}
  td:nth-child(4):before{{content:'Lumen: ';color:#8f877a;font-weight:400}}
  .oculto{{display:none}}
}}
</style></head><body>
<h1>Índice de recursos</h1>
<p class="origen">Origen: <a href="{esc(origen)}">{esc(origen)}</a> · {len(filas)} archivos · {total_gb:.1f} GB · {time.strftime('%d/%m/%Y')}{f' · se borraron {omitidos} vacíos (lista en {OMITIDOS})' if omitidos else ''}</p>
<p class="resumen-titulo">¿Se pueden usar en Lumen?</p>
<div class="resumen">
  <div class="dato d-si"><b>{si}</b><span>se pueden cargar en Lumen</span></div>
  <div class="dato d-no"><b>{no}</b><span>no abren en Lumen (protegidos, otros tipos…)</span></div>
  <div class="dato"><b>{otros}</b><span>no son módulos: paquetes .rar, el instalador…</span></div>
  <div class="dato d-err"><b>{err}</b><span>con error</span></div>
</div>{f'''
<p class="resumen-titulo">¿Se pueden publicar en la web de la iglesia?</p>
<div class="resumen">
  <div class="dato d-si"><b>{pub['libre']}</b><span>libres: se pueden publicar</span></div>
  <div class="dato d-permiso"><b>{pub['permiso']}</b><span>gratis del autor: pedir permiso antes</span></div>
  <div class="dato d-err"><b>{pub['derechos']}</b><span>con derechos de autor: no publicar</span></div>
  <div class="dato d-no"><b>{pub['revisar'] + pub['sinrev']}</b><span>por averiguar: tratarlos como con derechos</span></div>
</div>''' if hay_derechos else ''}
<details class="ayuda" open><summary>Cómo leer este índice</summary><ul>
<li><b>Archivo</b>: el nombre del archivo descargado (clic para abrirlo). Debajo, en gris, el nombre que tiene en la página.</li>
<li><b>¿Lumen?</b> — <span class="si">Sí</span>: se puede cargar en Lumen (Más → Biblioteca → Importar desde e-Sword).
 <span class="no">No: protegido</span>: viene cifrado y solo abre en e-Sword.
 <span class="no">No: Lumen aún no lee este tipo</span>: temas, devocionales, léxicos… (sí abren en e-Sword).
 <b>—</b>: no es un módulo.</li>
{'''<li><b>¿Publicar?</b> — <span class="pub pub-libre">Libre</span>: dominio público o licencia libre; se puede subir a la web de la iglesia citando la fuente.
 <span class="pub pub-permiso">Pedir permiso</span>: el autor o ministerio lo comparte gratis, pero hay que pedir permiso o revisar sus condiciones.
 <span class="pub pub-derechos">Con derechos</span>: tiene derechos de autor; no lo publiques (sí puedes usarlo tú).
 <span class="pub pub-revisar">Revisar</span>: no se identificó la editorial; trátalo como con derechos hasta averiguarlo.
 Es una orientación hecha a partir de los nombres, no una asesoría legal.</li>
''' if hay_derechos else ''}<li><b>Paquetes .rar</b>: traen muchos módulos juntos, probablemente los mismos que aparecen sueltos en esta lista. Se abren con 7-Zip o WinRAR.</li>
<li><b>Estado</b> — Descargado o Ya estaba descargado: está en tu computador, en la carpeta de su sección.
 <span class="err">Error</span>: el archivo ya no existe en MediaFire o la descarga falló; vuelve a ejecutar la herramienta para reintentar.</li>
</ul></details>
<div class="filtros" role="toolbar" aria-label="Filtrar">
  <button data-f="todo" aria-pressed="true">Todos ({len(filas)})</button>
  <button data-f="si" aria-pressed="false">Se cargan en Lumen ({si})</button>
  <button data-f="no" aria-pressed="false">No abren en Lumen ({no})</button>
  <button data-f="err" aria-pressed="false">Con error ({err})</button>{f'''
  <button data-f="pub-libre" aria-pressed="false">Se pueden publicar ({pub['libre']})</button>
  <button data-f="pub-permiso" aria-pressed="false">Pedir permiso ({pub['permiso']})</button>''' if hay_derechos else ''}
</div>"""]
    for seccion, lista in grupos.items():
        partes.append(f'<section><h2>{esc(seccion)} <small>({len(lista)})</small></h2><table>'
                      + ('<colgroup><col style="width:30%"><col style="width:11%"><col style="width:6%"><col style="width:17%">'
                         '<col style="width:22%"><col style="width:14%"></colgroup>'
                         '<tr><th>Archivo</th><th>Tipo</th><th>MB</th><th>¿Lumen?</th><th>¿Publicar?</th><th>Estado</th></tr>'
                         if hay_derechos else
                         '<colgroup><col style="width:38%"><col style="width:15%"><col style="width:8%"><col style="width:22%"><col style="width:17%"></colgroup>'
                         '<tr><th>Archivo</th><th>Tipo</th><th>MB</th><th>¿Lumen?</th><th>Estado</th></tr>'))
        for f in lista:
            ruta = urllib.parse.quote(f"{f['_ruta']}/{limpiar_nombre(f['archivo'], 150)}") if f['archivo'] else ''
            nombre = f'<a href="{ruta}">{esc(f["archivo"])}</a>' if f['estado'].startswith(('Descargado', 'Ya estaba')) else esc(f['archivo'] or f['nombre_en_pagina'])
            error = f['estado'].startswith('Error')
            cl = clase_lumen(f)
            lumen = f'<span class="{cl}">{esc(f["compatible_con_lumen"])}</span>'
            cp = clase_pub(f)
            publicar = ''
            if hay_derechos:
                motivo = f.get('derechos_motivo') or PUBLICAR.get(f.get('derechos', ''), ('', ''))[1]
                publicar = (f'<td><span class="pub pub-{cp}">{esc(f.get("derechos", ""))}</span>'
                            f'<small class="motivo">{esc(motivo)}</small></td>') if f.get('derechos') else '<td></td>'
            partes.append(f'<tr data-lumen="{cl}" data-err="{int(error)}" data-pub="{cp}"><td>{nombre}<br><small>{esc(f["nombre_en_pagina"])}</small></td>'
                          f'<td>{esc(f["tipo"])}</td><td>{esc(f["tamano_mb"])}</td><td>{lumen}</td>{publicar}'
                          f'<td class="{"err" if error else ""}">{esc(f["estado"])}</td></tr>')
        partes.append('</table></section>')
    partes.append("""<script>
document.querySelectorAll('.filtros button').forEach(function (b) {
  b.addEventListener('click', function () {
    var f = b.dataset.f;
    document.querySelectorAll('.filtros button').forEach(function (x) { x.setAttribute('aria-pressed', x === b) });
    document.querySelectorAll('section').forEach(function (s) {
      var visibles = 0;
      s.querySelectorAll('tr[data-lumen]').forEach(function (r) {
        var ver = f === 'todo' || (f === 'err' ? r.dataset.err === '1'
          : f.indexOf('pub-') === 0 ? r.dataset.pub === f.slice(4) : r.dataset.lumen === f);
        r.classList.toggle('oculto', !ver);
        if (ver) visibles++;
      });
      s.classList.toggle('oculto', visibles === 0);
    });
  });
});
</script>""")
    partes.append('</body></html>')
    (salida / 'indice.html').write_text('\n'.join(partes), encoding='utf-8')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('\nDetenido. Vuelve a ejecutarlo para continuar donde quedó.')
        sys.exit(130)
