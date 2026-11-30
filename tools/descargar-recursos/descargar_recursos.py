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
     navegador) con todo lo encontrado.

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

# Extensiones de e-Sword y lo que significan para Lumen
TIPOS = {
    '.bblx': ('Biblia', True), '.bbli': ('Biblia', False),
    '.cmtx': ('Comentario', True), '.cmti': ('Comentario', True),
    '.dctx': ('Diccionario', True), '.dcti': ('Diccionario', False),
    '.refx': ('Libro de referencia', False), '.refi': ('Libro de referencia', False),
    '.topx': ('Temas', False), '.devx': ('Devocional', False), '.mapx': ('Mapas', False),
    '.harx': ('Armonía', False), '.lexx': ('Léxico', False), '.prlx': ('Oraciones', False),
    '.zip': ('Comprimido (.zip)', None), '.rar': ('Comprimido (.rar)', None), '.7z': ('Comprimido (.7z)', None),
    '.exe': ('Instalador de Windows', None),
}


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
            return urllib.parse.unquote(p)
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
    ext = Path(nombre).suffix.lower()
    etiqueta, en_lumen = TIPOS.get(ext, ('Otro', None))
    lumen = 'Sí' if en_lumen else ('No (solo e-Sword)' if en_lumen is False else '—')
    return etiqueta, lumen


def main(argv: list[str] | None = None, leer_url=leer) -> int:
    ap = argparse.ArgumentParser(description='Descarga ordenada de módulos de e-Sword enlazados a MediaFire.')
    ap.add_argument('pagina', nargs='?', default=PAGINA_POR_DEFECTO, help='Dirección de la página con los enlaces')
    ap.add_argument('--carpeta', default='recursos', help='Carpeta donde guardar todo (por defecto: recursos)')
    ap.add_argument('--solo-listar', action='store_true', help='Solo crea el índice; no descarga nada')
    ap.add_argument('--descomprimir', action='store_true', help='Abre los .zip descargados en su misma carpeta')
    ap.add_argument('--pausa', type=float, default=2.0, help='Segundos de espera entre descargas (por defecto 2)')
    ap.add_argument('--sin-subpaginas', action='store_true', help='Leer solo la página indicada')
    args = ap.parse_args(argv)

    salida = Path(args.carpeta)
    salida.mkdir(parents=True, exist_ok=True)
    print(f'Buscando enlaces en {args.pagina}')
    enlaces = recorrer_sitio(args.pagina, leer_url, max_paginas=1 if args.sin_subpaginas else 60, pausa=args.pausa / 2)
    print(f'Se encontraron {len(enlaces)} enlaces de MediaFire.\n')

    filas = []
    for i, e in enumerate(enlaces, 1):
        seccion = limpiar_nombre(e.seccion or 'Sin sección')
        print(f'[{i}/{len(enlaces)}] {seccion} — {e.texto or e.url}')
        try:
            clave = clave_carpeta(e.url)
            archivos = contenido_carpeta(clave, leer_url) if clave else [{'nombre': '', 'tamano': 0, 'ruta': '', 'pagina': e.url}]
        except (RuntimeError, ValueError, KeyError) as err:
            filas.append(fila_vacia(seccion, e, f'Error: {err}'))
            print(f'    ✗ {err}')
            continue
        for a in archivos:
            fila = fila_vacia(seccion, e, '')
            fila['archivo'] = a['nombre']
            fila['_ruta'] = '/'.join(x for x in (seccion, a['ruta'].replace(os.sep, '/')) if x)
            carpeta = salida / seccion / a['ruta']
            try:
                destino = carpeta / limpiar_nombre(a['nombre'], 150) if a['nombre'] else None
                ya = destino is not None and destino.exists() and (not a['tamano'] or destino.stat().st_size == a['tamano'])
                if ya:
                    fila['estado'] = 'Ya estaba descargado'
                    a['tamano'] = destino.stat().st_size
                elif args.solo_listar and a['nombre']:
                    fila['estado'] = 'Listado'
                else:
                    directo = enlace_directo(leer_url(a['pagina']))
                    if not directo:
                        raise RuntimeError('No se encontró el botón de descarga (¿el archivo fue eliminado?)')
                    nombre = a['nombre'] or nombre_desde_url(directo) or limpiar_nombre(e.texto) or 'archivo'
                    fila['archivo'] = nombre
                    destino = carpeta / limpiar_nombre(nombre, 150)
                    if args.solo_listar:
                        fila['estado'] = 'Listado'
                    elif destino.exists():
                        fila['estado'] = 'Ya estaba descargado'
                        a['tamano'] = destino.stat().st_size
                    else:
                        a['tamano'] = bajar(directo, destino, a['tamano'])
                        fila['estado'] = 'Descargado'
                        time.sleep(args.pausa)
                if args.descomprimir and destino is not None and destino.exists() and destino.suffix.lower() == '.zip':
                    with zipfile.ZipFile(destino) as z:
                        z.extractall(destino.with_suffix(''))
                    fila['estado'] += ' y descomprimido'
                if a['tamano']:
                    fila['tamano_mb'] = f"{a['tamano'] / 1e6:.1f}"
                fila['tipo'], fila['compatible_con_lumen'] = tipo_de(fila['archivo'])
                print(f"    ✓ {fila['archivo']} — {fila['estado']}")
            except (RuntimeError, zipfile.BadZipFile, OSError) as err:
                fila['estado'] = f'Error: {err}'
                print(f'    ✗ {err}')
            filas.append(fila)

    escribir_indices(salida, filas, args.pagina)
    ok = sum(1 for f in filas if not f['estado'].startswith('Error'))
    print(f'\nListo: {ok} de {len(filas)} archivos. Índice en {salida / "indice.csv"} y {salida / "indice.html"}')
    return 0 if ok == len(filas) else 1


def fila_vacia(seccion: str, e: Enlace, estado: str) -> dict:
    return {'seccion': seccion, 'nombre_en_pagina': e.texto, 'archivo': '', 'tamano_mb': '', 'tipo': '',
            'compatible_con_lumen': '', 'enlace_original': e.url, 'estado': estado, '_ruta': seccion}


def escribir_indices(salida: Path, filas: list[dict], origen: str) -> None:
    campos = ['seccion', 'nombre_en_pagina', 'archivo', 'tamano_mb', 'tipo', 'compatible_con_lumen', 'enlace_original', 'estado']
    with open(salida / 'indice.csv', 'w', newline='', encoding='utf-8-sig') as f:  # con BOM: Excel lo abre bien
        w = csv.DictWriter(f, fieldnames=campos, extrasaction='ignore')
        w.writeheader()
        w.writerows(filas)

    grupos: dict[str, list[dict]] = {}
    for f in filas:
        grupos.setdefault(f['seccion'], []).append(f)
    esc = html.escape
    partes = [f'''<!doctype html><html lang="es"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Índice de recursos</title>
<style>body{{font-family:system-ui,sans-serif;max-width:960px;margin:24px auto;padding:0 16px;color:#1e1b16}}
h1{{font-family:Georgia,serif}}h2{{margin-top:32px;color:#96661c}}table{{width:100%;border-collapse:collapse;font-size:14px}}
td,th{{text-align:left;padding:6px 8px;border-bottom:1px solid #e6e0d4;vertical-align:top}}.err{{color:#b03a2e}}
.si{{color:#2e7d32;font-weight:600}}small{{color:#8f877a}}</style></head><body>
<h1>Índice de recursos</h1><p><small>Origen: <a href="{esc(origen)}">{esc(origen)}</a> · {len(filas)} archivos</small></p>''']
    for seccion, lista in grupos.items():
        partes.append(f'<h2>{esc(seccion)}</h2><table><tr><th>Archivo</th><th>Tipo</th><th>MB</th><th>¿Lumen?</th><th>Estado</th></tr>')
        for f in lista:
            ruta = urllib.parse.quote(f"{f['_ruta']}/{limpiar_nombre(f['archivo'], 150)}") if f['archivo'] else ''
            nombre = f'<a href="{ruta}">{esc(f["archivo"])}</a>' if f['estado'].startswith(('Descargado', 'Ya estaba')) else esc(f['archivo'] or f['nombre_en_pagina'])
            clase = 'err' if f['estado'].startswith('Error') else ''
            lumen = f'<span class="si">Sí</span>' if f['compatible_con_lumen'] == 'Sí' else esc(f['compatible_con_lumen'])
            partes.append(f'<tr><td>{nombre}<br><small>{esc(f["nombre_en_pagina"])}</small></td><td>{esc(f["tipo"])}</td>'
                          f'<td>{esc(f["tamano_mb"])}</td><td>{lumen}</td><td class="{clase}">{esc(f["estado"])}</td></tr>')
        partes.append('</table>')
    partes.append('</body></html>')
    (salida / 'indice.html').write_text('\n'.join(partes), encoding='utf-8')


if __name__ == '__main__':
    try:
        sys.exit(main())
    except KeyboardInterrupt:
        print('\nDetenido. Vuelve a ejecutarlo para continuar donde quedó.')
        sys.exit(130)
