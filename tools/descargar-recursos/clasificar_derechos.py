"""Clasifica los archivos de indice.csv según si se pueden volver a publicar.

Uso: python3 clasificar_derechos.py recursos/indice.csv derechos.csv
Es una orientación, no asesoría legal.
"""
import csv
import re
import sys
import unicodedata
from collections import Counter

LIBRE, PERMISO, DERECHOS, REVISAR, NA = 'Libre', 'Pedir permiso', 'Con derechos', 'Revisar', 'No aplica'
BIB = {'Biblias', 'Comentarios', 'Libros'}  # donde los nombres de Biblias no se confunden


def norm(t: str) -> str:
    t = unicodedata.normalize('NFD', t.lower())
    t = ''.join(c for c in t if unicodedata.category(c) != 'Mn').replace('-', ' ')
    return re.sub(r'\s+', ' ', t)


def cd(editorial: str) -> str:
    return f'Tiene derechos de autor ({editorial}).'


TRAD = 'El autor es antiguo, pero la traducción al español puede ser moderna y tener derechos: averigua quién la hizo.'
MODERNA = 'Obra o traducción moderna: tiene derechos de autor.'
VATICANO = 'Tiene derechos de autor (Librería Editrice Vaticana): se puede citar, pero publicar el texto completo requiere permiso.'

# (categoría, patrones, motivo, secciones o None). Gana la primera regla que coincide.
REGLAS = [
    # ——— No son obras
    (NA, ['e sword 15', 'e sword 14'], 'Programa e-Sword: es gratuito, pero mejor enlazar a e-sword.net para ofrecer siempre la versión oficial.', None),
    # ——— Excepciones con derechos que deben ir antes que otras reglas
    (DERECHOS, ['vila escuain'], cd('Editorial CLIE'), None),
    (DERECHOS, ['haley'], cd('Editorial CLIE'), None),
    (DERECHOS, ['interconfesional'], cd('Sociedades Bíblicas Unidas y Verbo Divino'), None),
    (DERECHOS, ['biblico adventista'], cd('Asociación Casa Editora Sudamericana'), None),
    (DERECHOS, ['metzger'], cd('Sociedades Bíblicas Unidas'), None),
    (DERECHOS, ['hanna'], cd('Editorial Mundo Hispano'), None),
    (DERECHOS, ['juan jose de la torre', 'stringer'], MODERNA, None),
    (DERECHOS, ['martires fox'], cd('Editorial CLIE'), None),
    # ——— Libres: dominio público o licencia libre
    (LIBRE, ['reina 1569'], 'Traducción de Casiodoro de Reina (1569): dominio público.', None),
    (LIBRE, ['1858', '1862', '1865'], 'Edición del siglo XIX: dominio público.', BIB),
    (LIBRE, ['reina valera 1909'], 'Reina-Valera 1909: dominio público.', None),
    (LIBRE, ['version moderna 1929'], 'Versión Moderna de H. B. Pratt (1893, ed. 1929): se considera de dominio público.', None),
    (LIBRE, ['torres amat'], 'Traducción de Félix Torres Amat (1825): dominio público.', None),
    (LIBRE, ['scio de san miguel'], 'Traducción de Felipe Scío (1797): dominio público.', None),
    (LIBRE, ['textus receptus 1624'], 'Texto griego de 1624: dominio público.', None),
    (LIBRE, ['casiodoro de reina'], 'Escrito de Casiodoro de Reina (siglo XVI): dominio público.', None),
    (LIBRE, ['austin sparks'], 'T. Austin-Sparks pidió que sus escritos se compartan gratis, sin cambios y sin cobrar (austin-sparks.net).', None),
    (LIBRE, ['biblia libre'], 'Versión Biblia Libre: licencia libre Creative Commons; hay que citar la fuente.', None),
    (LIBRE, ['version hispano'], 'Versión Hispano-Americana del Nuevo Testamento (1916): dominio público.', None),
    (LIBRE, ['pablo besson'], 'Nuevo Testamento de Pablo Besson (1919); el autor murió en 1932: dominio público en la mayoría de los países.', None),
    (LIBRE, ['morphological analysis codes'], 'Códigos morfológicos de Maurice Robinson: dominio público.', None),
    # ——— Pedir permiso: autores o ministerios que comparten gratis
    (PERMISO, ['reeves', 'partain'], 'Bill H. Reeves y Wayne Partain comparten sus estudios gratis; pide permiso antes de publicarlos.', None),
    (PERMISO, ['luevano'], 'Lorenzo Luévano comparte sus estudios gratis; pide permiso antes de publicarlos.', None),
    (PERMISO, ['copeland'], 'Mark A. Copeland («Executable Outlines») permite usar sus estudios gratis; revisa sus condiciones.', None),
    (PERMISO, ['alvarenga', 'cogdill', 'ferrell jenkins', 'maurice barnett', 'c r nichol', 'briseno', 'josue hernandez',
               'david rodriguez', 'hoswaldo moreno', 'mario moreno', 'armando ramirez', 'samuel hernandez', 'curry',
               'mcgarvey', 'harold barker', 'liberalismo en iglesias de cristo', 'doctrinas falsas tocante', 'la iglesia de cristo',
               'cantos espirituales', 'la copa', 'homosexualidad', 'juan 1.1', 'ideas extranas', 'vestuario de la mujer',
               'musica que dios autoriza', 'jose luis flores'],
     'Material de predicadores de iglesias de Cristo que suele compartirse gratis; pide permiso al autor.', None),
    (PERMISO, ['middletown'], 'Middletown Bible Church comparte sus estudios gratis; revisa sus condiciones o pide permiso.', None),
    (PERMISO, ['zukeran', 'gleghorn', 'closson', 'rood ', 'wade '],
     'Artículo de Probe Ministries: permiten copiarlo sin fines de lucro; revisa sus condiciones.', None),
    (PERMISO, ['keathley', 'herrick'], 'Artículo de bible.org: permite usarlo sin fines de lucro citando la fuente; revisa sus condiciones.', None),
    (PERMISO, ['darby', 'kelly ', 'bellett', 'anstey', 'fereday', 'ritchie', 'hoste', 'aitken', 'escuain'],
     'Autor clásico de los Hermanos; la traducción suele ser de SEDIN (Santiago Escuain), que permite copiar sin fines de lucro citando la fuente. Revisa sus condiciones.', None),
    (PERMISO, ['guzik'], 'Enduring Word (David Guzik) ofrece sus comentarios gratis en internet; pide permiso para publicarlos.', None),
    # ——— Revisar: depende de la edición
    (REVISAR, ['purificada'], 'Es una revisión moderna aunque diga «1602»: averigua su licencia.', None),
    (REVISAR, ['vulgate', 'vulgata'], 'La Vulgata Clementina es libre; la Nova Vulgata no. Averigua cuál es.', None),
    (REVISAR, ['septuaginta'], 'Depende de la edición: la de Rahlfs tiene derechos.', None),
    (DERECHOS, ['nestle aland'], cd('Sociedad Bíblica Alemana'), None),
    (DERECHOS, ['cevallos'], cd('Editorial Mundo Hispano'), None),
    (DERECHOS, ['translators amalgamated'], MODERNA, None),
    (REVISAR, ['interlineal'], 'El texto griego es antiguo, pero la traducción interlineal al español es de alguien: averigua quién.', None),
    (REVISAR, ['nt griego', 'transliterated'], 'Depende de la edición del texto: averigua cuál es.', None),
    (REVISAR, ['reina valera 1997', 'reina valera 2009', 'independiente 2012', 'reina valera 2017'],
     'Revisión moderna de la Reina-Valera: averigua quién la publica.', None),
    (REVISAR, ['calvino', 'catena aurea', 'santo tomas', 'tomas de aquino', 'josefo', 'eusebio', 'herodoto', 'suetonio',
               'doce cesares', 'san agustin', 'didache', 'hermas', 'ireneo', 'padres apostolicos', 'enoc', 'evangelio de felipe',
               '95 tesis', 'zuinglio', '39 articulos', 'martir de las catacumbas', 'moody', 'ryle', 'pink ', 'spurgeon - la',
               'charles spurgeon', 'san pio x', 'junemann', 'strong - tabernaculo', 'tabernaculo de israel', 'gordon ', 'carroll',
               'barrows', 'steele', 'gray ', 'hitchcock', 'nave', 'thayer', 'robinson', 'enciclopedia catolica', 'ellen g. white',
               'ellen g white', 'como ser salvo', 'ana judson', 'mcbroom', 'buntin', 'thomson', 'grandes temas de la biblia',
               'comunion con dios'], TRAD, None),
    # ——— Con derechos: Biblias y sus notas
    (DERECHOS, ['reina valera 1960'], cd('Sociedades Bíblicas en América Latina'), None),
    (DERECHOS, ['reina valera actualizada'], cd('Editorial Mundo Hispano'), None),
    (DERECHOS, ['contemporanea'], cd('Sociedades Bíblicas Unidas'), BIB),
    (DERECHOS, ['sociedad biblica trinitaria'], cd('Sociedad Bíblica Trinitaria'), None),
    (DERECHOS, ['reina valera 1977'], cd('Editorial CLIE'), None),
    (DERECHOS, ['reina valera 1995', 'rv 1995'], cd('Sociedades Bíblicas Unidas'), None),
    (DERECHOS, ['nueva reina valera 2000'], cd('Sociedad Bíblica Emanuel'), None),
    (DERECHOS, ['reina valera gomez'], cd('Humberto Gómez'), None),
    (DERECHOS, ['reina valera brg'], MODERNA, None),
    (DERECHOS, ['biblia de las americas', 'biblia de los hispanos', 'amplificada'], cd('The Lockman Foundation'), None),
    (DERECHOS, ['nueva version internacional', 'biblia al dia', 'nueva biblia viva'], cd('Biblica'), None),
    (DERECHOS, ['latinoamericana'], cd('San Pablo y Verbo Divino'), BIB),
    (DERECHOS, ['lenguaje sencillo', 'dios habla hoy', 'lenguaje actual', 'exegesis y traduccion', 'metzger', 'tamez'], cd('Sociedades Bíblicas Unidas'), None),
    (DERECHOS, ['palabra de dios para todos'], cd('Centro Mundial de Traducción de la Biblia'), None),
    (DERECHOS, ['nueva traduccion viviente'], cd('Tyndale House Foundation'), None),
    (DERECHOS, ['biblia de jerusalen', 'nueva biblia de jerusalen'], cd('Desclée De Brouwer'), None),
    (DERECHOS, ['nacar', 'bover', 'biblia comentada', 'suma teologica'], cd('Biblioteca de Autores Cristianos'), None),
    (DERECHOS, ['peregrino', 'nuestro pueblo'], cd('Ediciones Mensajero'), BIB),
    (DERECHOS, ['nuevo mundo', 'tnm', 'perspicacia'], cd('Watch Tower'), None),
    (DERECHOS, ['peshitta'], cd('B&H Español'), None),
    (DERECHOS, ['biblia textual'], cd('Sociedad Bíblica Iberoamericana'), None),
    (DERECHOS, ['america 2010'], cd('Casa de la Biblia'), None),
    (DERECHOS, ['nueva biblia espanola'], cd('Ediciones Cristiandad'), None),
    (DERECHOS, ['martin nieto'], cd('San Pablo'), None),
    (DERECHOS, ['serafin de ausejo'], cd('Herder'), None),
    (DERECHOS, ['recobro'], cd('Living Stream Ministry'), None),
    (DERECHOS, ['libro del pueblo de dios'], cd('Fundación Palabra de Vida'), None),
    (DERECHOS, ['navarra', 'eunsa'], cd('EUNSA'), None),
    (DERECHOS, ['hebraica stuttgartensia'], cd('Sociedad Bíblica Alemana'), None),
    (DERECHOS, ['stern'], cd('Messianic Jewish Publishers'), None),
    (DERECHOS, ['kadosh', 'israelita nazarena', 'buena noticia', 'arcas fernandez', 'juan jose de la torre', 'fuentes de mendiola',
                'siglo de oro', 'jubileo', 'stendal', 'expositor', 'parafrasis', 'castillian', 'nombre verdadero', 'codigo real',
                'brit xadasha', 'cebiha', 'diaglott'], MODERNA, BIB),
    # ——— Con derechos: comentarios y obras de editoriales
    (DERECHOS, ['jamieson'], cd('Casa Bautista de Publicaciones'), None),
    (DERECHOS, ['matthew henry', 'robertson', 'barclay', 'william macdonald', 'macdonald', 'keil', 'samuel vila', 'tesoro de david',
                'estudio spurgeon', 'ropero', 'hodge', 'ms terry', 'clarence hale', 'figuras de diccion'], cd('Editorial CLIE u otra editorial'), None),
    (DERECHOS, ['beacon'], cd('Casa Nazarena de Publicaciones'), None),
    (DERECHOS, ['diario vivir', 'plenitud', 'nelson', 'caribe', 'strong'], cd('Grupo Nelson / Editorial Caribe'), None),
    (DERECHOS, ['macarthur', 'ryrie', 'portavoz', 'trenchard', 'chafer', 'pentecost'], cd('Editorial Portavoz u otra editorial'), None),
    (DERECHOS, ['wiersbe', 'james k smith', 'james smith', 'vida plena', 'thompson', 'pearlman', 'boyer', 'maxwell'], cd('Editorial Vida u otra editorial'), None),
    (DERECHOS, ['mundo hispano', 'walton', 'hanna', 'chavez', 'tuggy', 'swanson', 'multilexico'], cd('Editorial Mundo Hispano u otra editorial'), None),
    (DERECHOS, ['vaticano', 'juan pablo ii', 'benedicto xvi', 'catecismo', 'compendio de la doctrina', 'derecho canonico', 'denzinger',
                'aparecida'], VATICANO, None),
    (DERECHOS, ['real academia', 'ortografia de la lengua'], cd('Real Academia Española'), None),
    (DERECHOS, ['grudem', 'garrett', 'keener', 'mcdowell', 'ff bruce', 'sproul', 'bahnsen', 'frankl', 'flankl', 'werner keller',
                'justo gonzalez', 'fred wight', 'quasten', 'trevijano', 'latourelle', 'bavinck', 'tito de la fuente', 'carballosa',
                'danyans', 'payne', 'baez', 'cumming', 'david horton', 'ray comfort', 'jclyde', 'jose flores', 'mohler',
                'dante gebel', 'chumney', 'vine', 'stedman', 'tatford', 'bercot', 'formacion teologica', 'biblia de estudio',
                'lockward', 'gooding', 'reyburn', 'zogbo', 'gines', 'aguirre', 'carlos bravo', 'ariel alvarez', 'steve martin',
                'pollard', 'sobrino', 'stringer', 'manual para novios', 'clerus', 'lectio divina', 'homilia', 'liturgia',
                'liturgico', 'adams ', 'backus', 'kittel', 'delgado jara', 'certeza', 'ravasi', 'pfeiffer', 'holman', 'tidwel',
                'schultz', 'manzanares', 'martens', 'rand', 'historia y palabra', 'harrison', 'bransby', 'rialp', 'herder',
                'ebenezer', 'sectas', 'mision', 'rafael ruiz', 'jesus de nazaret', 'pensadores', 'respuestas catolicas',
                'k anderson', 'ibalpe', 'volpi', 'teologico', 'symploke', 'citas morales', 'sinonimos', 'lambert',
                'teologia fundamental', 'filosofia', 'pensamiento contemporaneo', 'ferguson', 'pedro ortiz', 'apologetico',
                'evangelizacion', 'eclesiologia', 'burt', 'de andrade', 'concordancia doctrinal', 'pastoral', 'san juan de avila',
                'sacramentum mundi', 'catequetica', 'teologia moral', 'teologia catolica', 'time life', 'catequesis', 'enlow',
                'loken', 'san jeronimo', 'nuevo testamento y su mensaje', 'siglo 21', 'scofield', 'manley', 'von rechnitz',
                'biblia de referencia', 'auxiliar biblico', 'dificultades biblicas', 'patristica', 'descubre la biblia',
                'nuevo diccionario', 'diccionario biblico', 'enciclopedia', 'diccionario de teologia'], MODERNA, None),
]


def clasificar(fila: dict) -> tuple[str, str]:
    nombre = fila['archivo'] or fila['nombre_en_pagina']
    if nombre.lower().endswith(('.rar', '.zip', '.7z')):
        return NA, 'Paquete que mezcla obras libres y con derechos: no lo publiques tal cual.'
    texto = norm(nombre.rsplit('.', 1)[0] + ' | ' + fila['nombre_en_pagina'])
    for categoria, patrones, motivo, secciones in REGLAS:
        if secciones and fila['seccion'] not in secciones:
            continue
        if any(re.search(r'(?<![a-z0-9])' + re.escape(p.strip()) + r'(?![a-z0-9])', texto) for p in patrones):
            return categoria, motivo
    return REVISAR, 'No identifiqué al autor o la editorial: trátalo como con derechos hasta averiguarlo.'


def main() -> None:
    filas = list(csv.DictReader(open(sys.argv[1], encoding='utf-8-sig')))
    with open(sys.argv[2], 'w', newline='', encoding='utf-8-sig') as f:
        w = csv.writer(f)
        w.writerow(['archivo', 'derechos', 'motivo'])
        for r in filas:
            if r['archivo']:
                w.writerow([r['archivo'], *clasificar(r)])
    c = Counter((r['seccion'], clasificar(r)[0]) for r in filas)
    for (s, k), n in sorted(c.items()):
        print(f'{s:22} {k:14} {n}')
    print(Counter(clasificar(r)[0] for r in filas))
    if len(sys.argv) > 3:
        for r in filas:
            k, m = clasificar(r)
            if k in sys.argv[3].split(','):
                print(f"[{k}] {r['seccion']}: {r['archivo']}")


if __name__ == '__main__':
    main()
