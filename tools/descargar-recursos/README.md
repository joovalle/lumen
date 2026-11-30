# Descargar recursos de e-Sword (MediaFire)

Herramienta para bajar **ordenadamente** los módulos de e-Sword que una página
enlaza a MediaFire (por ejemplo, la página de
[Publicaciones JBS](https://sites.google.com/view/publicaciones-jbs/e-sword)).

Se ejecuta **en tu computador**, porque MediaFire no permite descargar desde
otra página web (ni desde Lumen).

## Qué hace

1. Lee la página y sus subpáginas, y reúne cada enlace de MediaFire con su
   nombre y la sección donde aparece (Biblias, Comentarios, Diccionarios…).
   También abre las **carpetas** de MediaFire.
2. Descarga cada archivo a una carpeta por sección, dentro de `recursos/`.
   Si se corta, vuelve a ejecutarlo: continúa donde quedó y no repite nada.
3. Crea `recursos/indice.csv` (se abre con Excel) y `recursos/indice.html`
   (se abre con el navegador). Ahí se ve cada archivo, su tipo, su tamaño y si
   **Lumen puede abrirlo** (`.bblx`, `.cmtx`, `.cmti` y `.dctx`).

## Cómo usarla

### Windows
1. Instala Python 3 desde <https://www.python.org/downloads/>. En el instalador,
   marca **«Add python.exe to PATH»**.
2. Copia esta carpeta (`descargar-recursos`) a tu computador.
3. Haz **doble clic en `Descargar.bat`**. Al terminar, los archivos quedan en la
   carpeta `recursos`.

### macOS o Linux
```bash
python3 descargar_recursos.py
```

### Opciones
| Opción | Para qué |
|---|---|
| `python3 descargar_recursos.py URL` | Usar otra página en lugar de la de Publicaciones JBS |
| `--solo-listar` | Solo crear el índice, sin descargar (rápido) |
| `--descomprimir` | Abrir los `.zip` descargados |
| `--carpeta NOMBRE` | Guardar en otra carpeta |
| `--pausa 5` | Esperar más entre descargas, si MediaFire empieza a fallar |
| `--sin-subpaginas` | Leer solo la página indicada |

En Windows, las opciones se escriben en una ventana de comandos, dentro de
esta carpeta: `py descargar_recursos.py --solo-listar`.

## Antes de publicar los archivos en la web de la iglesia

Descargar para uso personal es una cosa. **Volver a publicar** es distribuir, y
muchas obras de esas páginas tienen derechos de autor: RVR1960, NTV, NVI, LBLA,
el Matthew Henry en español, Vine y otras. Publicarlas sin permiso puede traer
reclamos de las editoriales y el cierre del sitio.

Recomendación:
- Publica en la web de la iglesia **solo las obras libres** (dominio público o
  licencia libre) o aquellas para las que tengas permiso.
- Para las demás, pon un **enlace a la página original**, que sigue siendo quien
  las publica. Lumen ya lo hace en su pantalla «Recursos».
- Envía `recursos/indice.csv` a quien mantiene Lumen para clasificar qué se
  puede publicar y qué conviene solo enlazar.

## Pruebas

```bash
python3 -m unittest test_descargar_recursos.py
```
Las pruebas usan una página y un MediaFire simulados; no se conectan a internet.
