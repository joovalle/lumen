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
   Si la página no tiene secciones, los ordena por tipo: `Biblias`,
   `Comentarios`, `Diccionarios`, `Libros`, `Paquetes comprimidos`…
   Si se corta, vuelve a ejecutarlo: continúa donde quedó y no repite nada.
3. Crea `recursos/indice.csv` (se abre con Excel) y `recursos/indice.html`
   (se abre con el navegador). Ahí se ve cada archivo, su tipo, su tamaño y si
   **Lumen puede abrirlo**. Para saberlo, abre cada módulo igual que Lumen
   (no se guía solo por la extensión), así que también detecta los módulos
   protegidos que solo abren en e-Sword.

## Cómo leer el índice

Arriba hay un resumen y unos botones para filtrar. En la columna **¿Lumen?**:

| Dice | Significa |
|---|---|
| **Sí** | Se puede cargar en Lumen: *Más → Biblioteca → Importar desde e-Sword*. Sirven `.bblx`, `.bbli`, `.cmtx`, `.cmti`, `.dctx`, `.dcti`, `.refx` y `.refi`. |
| **No: protegido** | Viene cifrado y solo abre en e-Sword. |
| **No: Lumen aún no lee este tipo** | Léxicos (`.lexi`), temas, devocionales… Sí abren en e-Sword. |
| **—** | No es un módulo: paquetes `.rar`/`.zip` o el instalador de e-Sword. |

Los paquetes `.rar` (`BIBLIAS.rar`, `COMENTARIOS.rar`…) traen muchos módulos
juntos, probablemente los mismos que aparecen sueltos. Se abren con 7-Zip o
WinRAR.

En la columna **¿Publicar?** (según la lista `derechos.csv`, que viene con la
herramienta):

| Dice | Significa |
|---|---|
| **Libre** | Dominio público o licencia libre: se puede subir a la web de la iglesia citando la fuente. |
| **Pedir permiso** | El autor o ministerio lo comparte gratis, pero hay que pedir permiso o revisar sus condiciones. |
| **Con derechos** | Tiene derechos de autor: no lo publiques (sí puedes usarlo tú). |
| **Revisar** | No se identificó la editorial: trátalo como con derechos hasta averiguarlo. |

Es una orientación hecha a partir de los nombres, no una asesoría legal. Si
averiguas algo (por ejemplo, que un autor te dio permiso), cambia su fila en
`derechos.csv` y vuelve a ejecutar la herramienta.

## Módulos vacíos

Si encuentra módulos **sin ningún contenido**, al final te pregunta si quieres
borrarlos. Los que borres quedan anotados en `recursos/omitidos.txt` para no
volver a descargarlos (si algún día quieres uno, borra su línea).
También se puede usar `--borrar-vacios` para borrarlos sin preguntar.

**¿Lo descargaste con la primera versión?** Vuelve a ejecutarla: no baja nada
de nuevo, quita los `+` de los nombres, ordena los archivos por tipo y rehace el
índice con la revisión de compatibilidad.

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
| `--borrar-vacios` | Borrar sin preguntar los módulos que no tienen contenido |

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
