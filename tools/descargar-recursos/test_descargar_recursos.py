"""Pruebas de descargar_recursos.py con una página y un «MediaFire» simulados.

Ejecutar:  python3 -m unittest test_descargar_recursos.py
"""
from __future__ import annotations

import base64
import csv
import http.server
import io
import json
import sqlite3
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

import descargar_recursos as dr


def modulo(sql: list[str]) -> bytes:
    """Un módulo SQLite de verdad, como los de e-Sword, en memoria."""
    with tempfile.TemporaryDirectory() as tmp:
        ruta = Path(tmp) / 'm.db'
        con = sqlite3.connect(ruta)
        for orden in sql:
            con.execute(orden)
        con.commit()
        con.close()
        return ruta.read_bytes()


BIBLIA_RTF = modulo([
    'CREATE TABLE Details (Title TEXT, Abbreviation TEXT)', "INSERT INTO Details VALUES ('RVR', 'RVR')",
    'CREATE TABLE Bible (Book INT, Chapter INT, Verse INT, Scripture TEXT)',
    r"INSERT INTO Bible VALUES (43, 3, 16, 'Porque de tal manera amó Dios al mundo\par')",
])
BIBLIA_HTML = modulo([  # .bbli: e-Sword 11+ / HD, texto en HTML
    'CREATE TABLE Bible (Book INT, Chapter INT, Verse INT, Scripture TEXT)',
    "INSERT INTO Bible VALUES (43, 3, 16, 'Porque de tal manera amó Dios al <i>mundo</i>')",
])
BIBLIA_CIFRADA = modulo([  # SQLite, pero con el texto cifrado (BLOB)
    'CREATE TABLE Bible (Book INT, Chapter INT, Verse INT, Scripture BLOB)',
    "INSERT INTO Bible VALUES (43, 3, 16, x'8f3a00c1ff')",
])
COMENTARIO = modulo([
    'CREATE TABLE VerseCommentary (Book INT, ChapterBegin INT, ChapterEnd INT, VerseBegin INT, VerseEnd INT, Comments TEXT)',
    "INSERT INTO VerseCommentary VALUES (43, 3, 3, 16, 16, '<p>Nota</p>')",
])
DICCIONARIO = modulo([
    'CREATE TABLE Dictionary (Topic TEXT, Definition TEXT)', "INSERT INTO Dictionary VALUES ('AMOR', 'agapao')",
])
LIBRO = modulo(['CREATE TABLE Reference (Chapter TEXT, Content TEXT)', "INSERT INTO Reference VALUES ('Prefacio', '<p>Texto</p>')"])
LEXICO = modulo(['CREATE TABLE Lexicon (Topic TEXT, Definition TEXT)', "INSERT INTO Lexicon VALUES ('G26', 'agape')"])

ZIP = io.BytesIO()
with zipfile.ZipFile(ZIP, 'w') as z:
    z.writestr('Strong.dctx', DICCIONARIO)
ARCHIVOS = {
    '/dl/RVR1960.bblx': BIBLIA_RTF,
    '/dl/MH.cmti': COMENTARIO,
    '/dl/Vine.dctx': DICCIONARIO,
    '/dl/Strong.zip': ZIP.getvalue(),
    '/dl/Reina+Valera+1862.bbli': BIBLIA_HTML,
    '/dl/Biblia+de+las+Americas.bblx': b'\x93e-Sword protegido' + b'\x00' * 400,
    '/dl/Cifrada.bbli': BIBLIA_CIFRADA,
    '/dl/Josefo.refi': LIBRO,
    '/dl/e-Sword+15.2.exe': b'MZ' + b'\x00' * 300,
}


class Servidor(http.server.BaseHTTPRequestHandler):
    pedidos: list[str] = []

    def do_GET(self):  # noqa: N802
        Servidor.pedidos.append(self.path)
        datos = ARCHIVOS.get(self.path)
        if datos is None:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header('Content-Type', 'application/octet-stream')
        self.send_header('Content-Length', str(len(datos)))
        self.end_headers()
        self.wfile.write(datos)

    def log_message(self, *args):
        pass


def boton(base: str, ruta: str) -> str:
    return f'<a class="input popsok" aria-label="Download file" href="{base}{ruta}" id="downloadButton">Descargar</a>'


class Pruebas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Servidor)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{cls.srv.server_port}'
        sitio = 'https://sites.google.com/view/publicaciones-jbs/e-sword'
        plano = 'https://sites.google.com/view/otra-iglesia/modulos'
        envuelto = 'https://www.google.com/url?q=https%3A%2F%2Fwww.mediafire.com%2Ffile%2Fabc123%2FRVR1960.bblx%2Ffile&amp;sa=D'
        mf = 'https://www.mediafire.com/file'
        cls.paginas = {
            sitio: f'''<html><head><script>var a = "<a href='https://www.mediafire.com/file/xxx'>"</script></head><body>
                <h1 id="h.1">e-Sword</h1>
                <h2 id="h.2"><span>Biblias</span> <b>en español</b></h2>
                <p><a href="{envuelto}">Reina Valera 1960</a></p>
                <h2>Comentarios</h2>
                <a href="{mf}/def456/MH.cmti/file"><img alt="Matthew Henry"></a>
                <a href="{mf}/gone/borrado.bblx/file">Archivo borrado</a>
                <div role="heading" aria-level="2"><div>Diccionarios</div></div>
                <a href="https://www.mediafire.com/folder/fold789/Diccionarios">Carpeta de diccionarios</a>
                <a href="/view/publicaciones-jbs/e-sword/libros">Libros</a>
                <a href="/view/otro-sitio/pagina">Fuera del sitio</a>
                <a href="https://ejemplo.com">Otro enlace</a>
            </body></html>''',
            sitio + '/libros': f'''<h3>Libros</h3><a href="{mf}/zip1/Strong.zip/file">Strong</a>
                <a href="{mf}/def456/MH.cmti/file">Repetido</a>''',
            # Página sin títulos de sección, como la de Publicaciones JBS
            plano: f'''<p><a href="{mf}/x1/e-Sword+15.2.exe/file">DESCARGUE EL INSTALADOR</a></p>
                <p><a href="{mf}/x2/Reina+Valera+1862.bbli/file">REINA-VALERA 1862</a></p>
                <p><a href="{mf}/x3/Biblia+de+las+Americas.bblx/file">LA BIBLIA DE LAS AMÉRICAS</a></p>
                <p><a href="{mf}/x4/Cifrada.bbli/file">CIFRADA</a></p>
                <p><a href="{mf}/x5/Josefo.refi/file">JOSEFO</a></p>
                <p><a href="{mf}/def456/MH.cmti/file">MATTHEW HENRY</a></p>''',
            f'{mf}/abc123/RVR1960.bblx/file': boton(base, '/dl/RVR1960.bblx'),
            f'{mf}/def456/MH.cmti/file':
                f'<a class="input" id="downloadButton" href="#" data-scrambled-url="{base64.b64encode(f"{base}/dl/MH.cmti".encode()).decode()}">D</a>',
            f'{mf}/gone/borrado.bblx/file': '<p>El archivo fue eliminado</p>',
            f'{mf}/q1/Vine.dctx/file': boton(base, '/dl/Vine.dctx'),
            f'{mf}/zip1/Strong.zip/file': boton(base, '/dl/Strong.zip'),
            f'{mf}/x1/e-Sword+15.2.exe/file': boton(base, '/dl/e-Sword+15.2.exe'),
            f'{mf}/x2/Reina+Valera+1862.bbli/file': boton(base, '/dl/Reina+Valera+1862.bbli'),
            f'{mf}/x3/Biblia+de+las+Americas.bblx/file': boton(base, '/dl/Biblia+de+las+Americas.bblx'),
            f'{mf}/x4/Cifrada.bbli/file': boton(base, '/dl/Cifrada.bbli'),
            f'{mf}/x5/Josefo.refi/file': boton(base, '/dl/Josefo.refi'),
        }
        cls.base = base
        cls.sitio = sitio
        cls.plano = plano

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def setUp(self):
        self.visitas: list[str] = []
        Servidor.pedidos.clear()

    def leer_falso(self, url):
        self.visitas.append(url)
        if url.startswith('https://www.mediafire.com/api/1.5/folder/get_content.php'):
            if 'content_type=files' in url:
                return json.dumps({'response': {'folder_content': {'files': [{
                    'filename': 'Vine.dctx', 'size': str(len(ARCHIVOS['/dl/Vine.dctx'])), 'quickkey': 'q1',
                    'links': {'normal_download': 'https://www.mediafire.com/file/q1/Vine.dctx/file'}}], 'more_chunks': 'no'}}})
            return json.dumps({'response': {'folder_content': {'folders': [], 'more_chunks': 'no'}}})
        if url in self.paginas:
            return self.paginas[url]
        raise RuntimeError(f'No se pudo abrir {url}: 404')

    @staticmethod
    def indice(raiz: Path) -> list[dict]:
        with open(raiz / 'indice.csv', encoding='utf-8-sig') as f:
            return list(csv.DictReader(f))

    def test_lee_secciones_y_enlaces(self):
        enlaces, sub = dr.leer_pagina(self.sitio, self.paginas[self.sitio])
        self.assertEqual([(e.seccion, e.texto) for e in enlaces], [
            ('Biblias en español', 'Reina Valera 1960'), ('Comentarios', 'Matthew Henry'),
            ('Comentarios', 'Archivo borrado'), ('Diccionarios', 'Carpeta de diccionarios'),
        ])
        self.assertEqual(enlaces[0].url, 'https://www.mediafire.com/file/abc123/RVR1960.bblx/file')
        self.assertIn(self.sitio + '/libros', sub)

    def test_enlace_directo(self):
        self.assertEqual(dr.enlace_directo(self.paginas['https://www.mediafire.com/file/def456/MH.cmti/file']), f'{self.base}/dl/MH.cmti')
        self.assertIsNone(dr.enlace_directo('<p>nada</p>'))

    def test_descarga_completa_y_reanudacion(self):
        with tempfile.TemporaryDirectory() as tmp:
            args = [self.sitio, '--carpeta', tmp, '--pausa', '0', '--descomprimir']
            codigo = dr.main(args, leer_url=self.leer_falso)
            self.assertEqual(codigo, 1)  # hay un archivo borrado
            raiz = Path(tmp)
            self.assertEqual((raiz / 'Biblias en español' / 'RVR1960.bblx').read_bytes(), ARCHIVOS['/dl/RVR1960.bblx'])
            self.assertTrue((raiz / 'Comentarios' / 'MH.cmti').exists())
            self.assertTrue((raiz / 'Diccionarios' / 'Vine.dctx').exists())
            self.assertTrue((raiz / 'Libros' / 'Strong' / 'Strong.dctx').exists())  # .zip abierto
            filas = self.indice(raiz)
            self.assertEqual(len(filas), 5)  # el repetido de la subpágina no se cuenta dos veces
            estados = {f['archivo']: f['estado'] for f in filas}
            self.assertEqual(estados['RVR1960.bblx'], 'Descargado')
            self.assertTrue(estados['borrado.bblx'].startswith('Error'))
            lumen = {f['archivo']: f['compatible_con_lumen'] for f in filas}
            self.assertEqual(lumen['MH.cmti'], 'Sí')
            self.assertEqual(lumen['RVR1960.bblx'], 'Sí')
            html = (raiz / 'indice.html').read_text(encoding='utf-8')
            self.assertIn('Biblias en español', html)
            self.assertIn('Cómo leer este índice', html)
            # Segunda vez: no vuelve a descargar ni a visitar MediaFire por lo que ya está
            Servidor.pedidos.clear()
            self.visitas.clear()
            dr.main(args, leer_url=self.leer_falso)
            estados = {r['archivo']: r['estado'] for r in self.indice(raiz)}
            self.assertTrue(estados['RVR1960.bblx'].startswith('Ya estaba'))
            self.assertTrue(estados['Vine.dctx'].startswith('Ya estaba'))
            self.assertEqual(Servidor.pedidos, [])
            self.assertNotIn('https://www.mediafire.com/file/abc123/RVR1960.bblx/file', self.visitas)

    def test_pagina_sin_secciones_ordena_por_tipo_y_revisa_cada_modulo(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            dr.main([self.plano, '--carpeta', tmp, '--pausa', '0'], leer_url=self.leer_falso)
            self.assertTrue((raiz / 'Biblias' / 'Reina Valera 1862.bbli').exists())  # sin «+»
            self.assertTrue((raiz / 'Comentarios' / 'MH.cmti').exists())
            self.assertTrue((raiz / 'Libros' / 'Josefo.refi').exists())
            self.assertTrue((raiz / 'Programa e-Sword' / 'e-Sword 15.2.exe').exists())
            self.assertFalse((raiz / dr.SIN_SECCION).exists())
            lumen = {f['archivo']: f['compatible_con_lumen'] for f in self.indice(raiz)}
            self.assertEqual(lumen['Reina Valera 1862.bbli'], 'Sí')
            self.assertEqual(lumen['Biblia de las Americas.bblx'], dr.PROTEGIDO)
            self.assertEqual(lumen['Cifrada.bbli'], dr.PROTEGIDO)
            self.assertEqual(lumen['Josefo.refi'], dr.SI)  # libros: Lumen ya los lee
            self.assertEqual(lumen['e-Sword 15.2.exe'], '—')
            html = (raiz / 'indice.html').read_text(encoding='utf-8')
            self.assertLess(html.index('<h2>Biblias'), html.index('<h2>Comentarios'))
            self.assertLess(html.index('<h2>Comentarios'), html.index('<h2>Programa e-Sword'))
            self.assertIn('data-lumen="si"', html)

    def test_reordena_lo_descargado_con_la_version_anterior(self):
        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            viejo = raiz / dr.SIN_SECCION
            viejo.mkdir()
            (viejo / 'Reina+Valera+1862.bbli').write_bytes(BIBLIA_HTML)
            (viejo / 'MH.cmti').write_bytes(COMENTARIO)
            dr.main([self.plano, '--carpeta', tmp, '--pausa', '0'], leer_url=self.leer_falso)
            self.assertTrue((raiz / 'Biblias' / 'Reina Valera 1862.bbli').exists())
            self.assertTrue((raiz / 'Comentarios' / 'MH.cmti').exists())
            self.assertFalse(viejo.exists())
            self.assertNotIn('/dl/Reina+Valera+1862.bbli', Servidor.pedidos)
            self.assertNotIn('/dl/MH.cmti', Servidor.pedidos)
            estados = {f['archivo']: f['estado'] for f in self.indice(raiz)}
            self.assertEqual(estados['Reina Valera 1862.bbli'], 'Ya estaba descargado')

    def test_solo_listar(self):
        with tempfile.TemporaryDirectory() as tmp:
            dr.main([self.sitio, '--carpeta', tmp, '--pausa', '0', '--solo-listar'], leer_url=self.leer_falso)
            self.assertFalse((Path(tmp) / 'Comentarios' / 'MH.cmti').exists())
            filas = self.indice(Path(tmp))
            self.assertIn('MH.cmti', [r['archivo'] for r in filas])
            self.assertEqual(Servidor.pedidos, [])

    def test_comentario_solo_por_libro_no_esta_vacio(self):
        datos = modulo([
            'CREATE TABLE VerseCommentary (Book INT, ChapterBegin INT, ChapterEnd INT, VerseBegin INT, VerseEnd INT, Comments TEXT)',
            'CREATE TABLE BookCommentary (Book INT, Comments TEXT)',
            "INSERT INTO BookCommentary VALUES (1, '<p>Génesis: introducción</p>')",
        ])
        vacio = modulo(['CREATE TABLE VerseCommentary (Book INT, ChapterBegin INT, VerseBegin INT, Comments TEXT)'])
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / 'Pearlman.cmti').write_bytes(datos)
            (Path(tmp) / 'Vacio.cmti').write_bytes(vacio)
            self.assertEqual(dr.revisar_modulo(Path(tmp) / 'Pearlman.cmti'), dr.SI)
            self.assertEqual(dr.revisar_modulo(Path(tmp) / 'Vacio.cmti'), 'No: el módulo está vacío')
            (Path(tmp) / 'Vine.lexi').write_bytes(LEXICO)
            self.assertEqual(dr.revisar_modulo(Path(tmp) / 'Vine.lexi'), dr.NO_LEE)

    def test_derechos_y_borrar_vacios(self):
        vacio = modulo(['CREATE TABLE Details (Title TEXT)', "INSERT INTO Details VALUES ('Libro vacío')",
                        'CREATE TABLE Reference (Title TEXT, Content TEXT)'])
        paginas = dict(self.paginas)
        pagina = 'https://sites.google.com/view/otra-iglesia/vacios'
        mf = 'https://www.mediafire.com/file'
        paginas[pagina] = (f'<a href="{mf}/x2/Reina+Valera+1862.bbli/file">RV 1862</a>'
                           f'<a href="{mf}/v1/Vacio.refi/file">VACÍO</a>')
        paginas[f'{mf}/v1/Vacio.refi/file'] = boton(self.base, '/dl/Vacio.refi')
        ARCHIVOS['/dl/Vacio.refi'] = vacio
        derechos = {'reina valera 1862.bbli': ('Libre', 'Edición del siglo XIX: dominio público.')}

        def leer(url):
            self.visitas.append(url)
            if url in paginas:
                return paginas[url]
            raise RuntimeError(f'No se pudo abrir {url}: 404')

        with tempfile.TemporaryDirectory() as tmp:
            raiz = Path(tmp)
            args = [pagina, '--carpeta', tmp, '--pausa', '0']
            # Sin permiso no se borra nada
            dr.main(args, leer_url=leer, derechos=derechos)
            self.assertTrue((raiz / 'Libros' / 'Vacio.refi').exists())
            filas = {f['archivo']: f for f in self.indice(raiz)}
            self.assertEqual(filas['Vacio.refi']['compatible_con_lumen'], dr.VACIO)
            self.assertEqual(filas['Reina Valera 1862.bbli']['derechos'], 'Libre')
            self.assertEqual(filas['Vacio.refi']['derechos'], dr.SIN_REVISAR)
            html = (raiz / 'indice.html').read_text(encoding='utf-8')
            self.assertIn('¿Se pueden publicar en la web de la iglesia?', html)
            self.assertIn('class="pub pub-libre">Libre', html)
            # Con permiso se borra y se anota para no volver a descargarlo
            dr.main(args + ['--borrar-vacios'], leer_url=leer, derechos=derechos)
            self.assertFalse((raiz / 'Libros' / 'Vacio.refi').exists())
            self.assertNotIn('Vacio.refi', [f['archivo'] for f in self.indice(raiz)])
            self.assertIn(f'{mf}/v1/Vacio.refi/file', (raiz / dr.OMITIDOS).read_text(encoding='utf-8'))
            Servidor.pedidos.clear()
            dr.main(args, leer_url=leer, derechos=derechos)
            self.assertFalse((raiz / 'Libros' / 'Vacio.refi').exists())
            self.assertNotIn('/dl/Vacio.refi', Servidor.pedidos)
            self.assertIn('se borraron 1 vacíos', (raiz / 'indice.html').read_text(encoding='utf-8'))

    def test_nombres_validos(self):
        self.assertEqual(dr.limpiar_nombre('Biblias: RV/1960?'), 'Biblias RV 1960')
        self.assertEqual(dr.desenvolver('https://www.google.com/url?q=https://x.com/a&sa=D'), 'https://x.com/a')
        self.assertEqual(dr.nombre_desde_url('https://www.mediafire.com/file/k/Reina+Valera+1960%2B.bbli/file'), 'Reina Valera 1960+.bbli')


if __name__ == '__main__':
    unittest.main()
