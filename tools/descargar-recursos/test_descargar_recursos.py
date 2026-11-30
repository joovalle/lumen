"""Pruebas de descargar_recursos.py con una página y un «MediaFire» simulados.

Ejecutar:  python3 -m unittest test_descargar_recursos.py
"""
import base64
import csv
import http.server
import io
import json
import tempfile
import threading
import unittest
import zipfile
from pathlib import Path

import descargar_recursos as dr

ZIP = io.BytesIO()
with zipfile.ZipFile(ZIP, 'w') as z:
    z.writestr('Strong.dctx', b'SQLite format 3\x00 diccionario')
ARCHIVOS = {
    '/dl/RVR1960.bblx': b'SQLite format 3\x00' + b'b' * 5000,
    '/dl/MH.cmti': b'SQLite format 3\x00' + b'c' * 3000,
    '/dl/Vine.dctx': b'SQLite format 3\x00' + b'd' * 2000,
    '/dl/Strong.zip': ZIP.getvalue(),
}


class Servidor(http.server.BaseHTTPRequestHandler):
    def do_GET(self):  # noqa: N802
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


class Pruebas(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), Servidor)
        threading.Thread(target=cls.srv.serve_forever, daemon=True).start()
        base = f'http://127.0.0.1:{cls.srv.server_port}'
        sitio = 'https://sites.google.com/view/publicaciones-jbs/e-sword'
        envuelto = 'https://www.google.com/url?q=https%3A%2F%2Fwww.mediafire.com%2Ffile%2Fabc123%2FRVR1960.bblx%2Ffile&amp;sa=D'
        cls.paginas = {
            sitio: f'''<html><head><script>var a = "<a href='https://www.mediafire.com/file/xxx'>"</script></head><body>
                <h1 id="h.1">e-Sword</h1>
                <h2 id="h.2"><span>Biblias</span> <b>en español</b></h2>
                <p><a href="{envuelto}">Reina Valera 1960</a></p>
                <h2>Comentarios</h2>
                <a href="https://www.mediafire.com/file/def456/MH.cmti/file"><img alt="Matthew Henry"></a>
                <a href="https://www.mediafire.com/file/gone/borrado.bblx/file">Archivo borrado</a>
                <div role="heading" aria-level="2"><div>Diccionarios</div></div>
                <a href="https://www.mediafire.com/folder/fold789/Diccionarios">Carpeta de diccionarios</a>
                <a href="/view/publicaciones-jbs/e-sword/libros">Libros</a>
                <a href="/view/otro-sitio/pagina">Fuera del sitio</a>
                <a href="https://ejemplo.com">Otro enlace</a>
            </body></html>''',
            sitio + '/libros': '''<h3>Libros</h3><a href="https://www.mediafire.com/file/zip1/Strong.zip/file">Strong</a>
                <a href="https://www.mediafire.com/file/def456/MH.cmti/file">Repetido</a>''',
            'https://www.mediafire.com/file/abc123/RVR1960.bblx/file':
                f'<a class="input popsok" aria-label="Download file" href="{base}/dl/RVR1960.bblx" id="downloadButton">Descargar</a>',
            'https://www.mediafire.com/file/def456/MH.cmti/file':
                f'<a class="input" id="downloadButton" href="#" data-scrambled-url="{base64.b64encode(f"{base}/dl/MH.cmti".encode()).decode()}">D</a>',
            'https://www.mediafire.com/file/gone/borrado.bblx/file': '<p>El archivo fue eliminado</p>',
            'https://www.mediafire.com/file/q1/Vine.dctx/file': f'<a href="{base}/dl/Vine.dctx" id="downloadButton">D</a>',
            'https://www.mediafire.com/file/zip1/Strong.zip/file': f'<a href="{base}/dl/Strong.zip" id="downloadButton">D</a>',
        }
        cls.base = base
        cls.sitio = sitio

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()

    def leer_falso(self, url):
        if url.startswith('https://www.mediafire.com/api/1.5/folder/get_content.php'):
            if 'content_type=files' in url:
                return json.dumps({'response': {'folder_content': {'files': [{
                    'filename': 'Vine.dctx', 'size': str(len(ARCHIVOS['/dl/Vine.dctx'])), 'quickkey': 'q1',
                    'links': {'normal_download': 'https://www.mediafire.com/file/q1/Vine.dctx/file'}}], 'more_chunks': 'no'}}})
            return json.dumps({'response': {'folder_content': {'folders': [], 'more_chunks': 'no'}}})
        if url in self.paginas:
            return self.paginas[url]
        raise RuntimeError(f'No se pudo abrir {url}: 404')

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
            with open(raiz / 'indice.csv', encoding='utf-8-sig') as f:
                filas = list(csv.DictReader(f))
            self.assertEqual(len(filas), 5)  # el repetido de la subpágina no se cuenta dos veces
            estados = {f['archivo'] or f['nombre_en_pagina']: f['estado'] for f in filas}
            self.assertEqual(estados['RVR1960.bblx'], 'Descargado')
            self.assertTrue(estados['Archivo borrado'].startswith('Error'))
            self.assertEqual({f['archivo']: f['compatible_con_lumen'] for f in filas}['MH.cmti'], 'Sí')
            self.assertIn('Biblias en español', (raiz / 'indice.html').read_text(encoding='utf-8'))
            # Segunda vez: no vuelve a descargar
            dr.main(args, leer_url=self.leer_falso)
            with open(raiz / 'indice.csv', encoding='utf-8-sig') as f:
                estados = {r['archivo']: r['estado'] for r in csv.DictReader(f) if r['archivo']}
            self.assertTrue(estados['RVR1960.bblx'].startswith('Ya estaba'))
            self.assertTrue(estados['Vine.dctx'].startswith('Ya estaba'))

    def test_solo_listar(self):
        with tempfile.TemporaryDirectory() as tmp:
            dr.main([self.sitio, '--carpeta', tmp, '--pausa', '0', '--solo-listar'], leer_url=self.leer_falso)
            self.assertFalse((Path(tmp) / 'Comentarios' / 'MH.cmti').exists())
            with open(Path(tmp) / 'indice.csv', encoding='utf-8-sig') as f:
                filas = list(csv.DictReader(f))
            self.assertIn('MH.cmti', [r['archivo'] for r in filas])

    def test_nombres_validos(self):
        self.assertEqual(dr.limpiar_nombre('Biblias: RV/1960?'), 'Biblias RV 1960')
        self.assertEqual(dr.desenvolver('https://www.google.com/url?q=https://x.com/a&sa=D'), 'https://x.com/a')


if __name__ == '__main__':
    unittest.main()
