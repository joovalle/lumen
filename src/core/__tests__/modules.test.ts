import { readFileSync } from 'node:fs'
import { gunzipSync } from 'node:zlib'
import { join } from 'node:path'
import initSqlJs, { type SqlJsStatic } from 'sql.js'
import { beforeAll, describe, expect, it } from 'vitest'
import { BOOKS } from '../canon'
import { BibleModule, BookModule, CommentaryModule, CrossRefModule, DictionaryModule, UnsupportedModuleError, buildMatch, openModule } from '../engine/modules'
import { verseKey } from '../reference'

let SQL: SqlJsStatic
beforeAll(async () => { SQL = await initSqlJs() })

const load = (file: string) =>
  new SQL.Database(gunzipSync(readFileSync(join(__dirname, '../../../public/modules', file))))

describe('Biblias del catálogo (formato e-Sword .bblx)', () => {
  it('RV1909: lee capítulos y coincide con el canon', () => {
    const m = openModule(load('rv1909.bblx.gz'), 'rv1909', 'rv1909') as BibleModule
    expect(m).toBeInstanceOf(BibleModule)
    expect(m.info.title).toBe('Reina-Valera 1909')
    for (const b of BOOKS) expect(m.info.books?.[b.n], b.osis).toBe(b.chapters)
    const john3 = m.chapter(43, 3)
    expect(john3[15].verse).toBe(16)
    expect(john3[15].html).toMatch(/^Porque de tal manera amó Dios al mundo/)
    expect(m.plain(verseKey(43, 3, 16), verseKey(43, 3, 17))).toMatch(/amó Dios.*Porque no envió Dios/)
  })

  it('búsqueda sin acentos, con frases y filtros', () => {
    const m = openModule(load('rv1909.bblx.gz'), 'rv1909', 'rv1909') as BibleModule
    const r = m.search('amo Dios mundo')
    expect(r.hits.some((h) => h.key === verseKey(43, 3, 16))).toBe(true)
    expect(r.hits[0].html).toContain('<mark>')
    const nt = m.search('"en el principio"', { from: verseKey(40, 1, 1), to: verseKey(66, 999, 999) })
    expect(nt.hits[0].key).toBe(verseKey(43, 1, 1))
    expect(Object.keys(nt.perBook).every((b) => Number(b) >= 40)).toBe(true)
    expect(m.search('   ').total).toBe(0)
  })
})

describe('buildMatch', () => {
  it('neutraliza la sintaxis de FTS', () => {
    expect(buildMatch('amor OR "fe esperanza" luz*')).toBe('"amor" "OR" "fe esperanza" "luz"*')
    expect(buildMatch('a:b (c)')).toBe('"a" "b" "c"')
  })
})

describe('referencias cruzadas', () => {
  it('Juan 3:16 tiene referencias ordenadas por votos', () => {
    const m = openModule(load('xref-openbible.sqlite.gz'), 'x', 'x') as CrossRefModule
    const refs = m.refs(verseKey(43, 3, 16))
    expect(refs.length).toBeGreaterThan(5)
    expect(refs[0].votes).toBeGreaterThanOrEqual(refs[1].votes)
  })
})

describe('comentarios y diccionarios de e-Sword', () => {
  it('lee un comentario .cmtx por versículo, capítulo y libro', () => {
    const db = new SQL.Database()
    db.run(`CREATE TABLE Details (Title TEXT, Abbreviation TEXT, Description TEXT)`)
    db.run(`INSERT INTO Details VALUES ('Comentario de prueba','CP','')`)
    db.run(`CREATE TABLE VerseCommentary (Book INT, ChapterBegin INT, VerseBegin INT, ChapterEnd INT, VerseEnd INT, Comments TEXT)`)
    db.run(`INSERT INTO VerseCommentary VALUES (43,3,14,3,17,'{\\b El amor} de Dios')`)
    db.run(`CREATE TABLE ChapterCommentary (Book INT, ChapterBegin INT, ChapterEnd INT, Comments TEXT)`)
    db.run(`INSERT INTO ChapterCommentary VALUES (43,3,3,'Nicodemo')`)
    db.run(`CREATE TABLE BookCommentary (Book INT, Comments TEXT)`)
    db.run(`INSERT INTO BookCommentary VALUES (43,'<p>Evangelio</p>')`)
    const m = openModule(db, 'c', 'c') as CommentaryModule
    expect(m).toBeInstanceOf(CommentaryModule)
    const entries = m.lookup(43, 3, 16)
    expect(entries.map((e) => e.scope)).toEqual(['verse', 'chapter', 'book'])
    expect(entries[0]).toEqual({ scope: 'verse', range: '3:14–17', html: '<b>El amor</b> de Dios' })
    expect(m.lookup(43, 3, 18).map((e) => e.scope)).toEqual(['chapter', 'book'])
    const ch = m.forChapter(43, 3)
    expect(ch.map((e) => [e.scope, e.from, e.to])).toEqual([['book', 0, 0], ['chapter', 0, 0], ['verse', 14, 17]])
    expect(m.forChapter(43, 4).map((e) => e.scope)).toEqual(['book'])
  })

  it('lee un diccionario .dctx (p. ej. léxico Strong)', () => {
    const db = new SQL.Database()
    db.run(`CREATE TABLE Dictionary (Topic TEXT, Definition TEXT)`)
    db.run(`INSERT INTO Dictionary VALUES ('H430','<b>elohim</b> dioses'),('H7225','reshit'),('G25','agapao')`)
    const m = openModule(db, 'd', 'd') as DictionaryModule
    expect(m.topics('h')).toEqual(['H430', 'H7225'])
    expect(m.definition('h430')).toBe('<b>elohim</b> dioses')
    expect(m.definition('X1')).toBeNull()
  })

  it('rechaza módulos desconocidos con un mensaje claro', () => {
    const db = new SQL.Database()
    db.run('CREATE TABLE Foo (a INT)')
    expect(() => openModule(db, 'u', 'u')).toThrow(UnsupportedModuleError)
  })
})

describe('variantes de comentarios (.cmti y otros)', () => {
  it('acepta columnas «Chapter»/«Verse» en lugar de «ChapterBegin»/«VerseBegin»', async () => {
    const SQL = await initSqlJs()
    const db = new SQL.Database()
    db.run(`CREATE TABLE Details (Title TEXT)`)
    db.run(`INSERT INTO Details VALUES ('MH completo')`)
    db.run(`CREATE TABLE BookCommentary (Book INT, Comments TEXT)`)
    db.run(`CREATE TABLE ChapterCommentary (Book INT, Chapter INT, Comments TEXT)`)
    db.run(`CREATE TABLE VerseCommentary (Book INT, ChapterBegin INT, ChapterEnd INT, VerseBegin INT, VerseEnd INT, Comments TEXT)`)
    db.run(`INSERT INTO ChapterCommentary VALUES (43, 3, 'Intro')`)
    db.run(`INSERT INTO VerseCommentary VALUES (43, 3, 3, 1, 8, '<p>Nota</p>')`)
    const m = openModule(db, 'c', 'c') as CommentaryModule
    expect(m.forChapter(43, 3).map((e) => e.scope)).toEqual(['chapter', 'verse'])
  })

  it('usa las tablas que entiende y explica la estructura cuando no entiende ninguna', async () => {
    const SQL = await initSqlJs()
    const db = new SQL.Database()
    db.run(`CREATE TABLE ChapterCommentary (Libro INT, Cap INT, Texto TEXT)`)
    expect(() => openModule(db, 'c', 'c')).toThrow(/ChapterCommentary\(Libro, Cap, Texto\)/)
  })
})

describe('formatos HTML de e-Sword 11+ / HD (.bbli, .dcti)', () => {
  it('abre una Biblia .bbli con el texto en HTML', async () => {
    const SQL = await initSqlJs()
    const db = new SQL.Database()
    db.run(`CREATE TABLE Details (Title NVARCHAR(255), Abbreviation NVARCHAR(50), Description TEXT, Strong BOOL, RightToLeft BOOL)`)
    db.run(`INSERT INTO Details VALUES ('Reina-Valera 1862', 'RV1862', 'NT y AT de 1862', 0, 0)`)
    db.run(`CREATE TABLE Bible (Book INT, Chapter INT, Verse INT, Scripture TEXT, PRIMARY KEY (Book, Chapter, Verse))`)
    db.run(`INSERT INTO Bible VALUES (43, 3, 16, 'Porque de tal manera amó Dios al mundo, que ha dado á su Hijo <i>unigénito</i>,<br/>para que todo aquel que en él cree, no se pierda')`)
    db.run(`INSERT INTO Bible VALUES (43, 3, 17, '<span style="color:#800000">Porque no envió Dios</span> su Hijo al mundo')`)
    const m = openModule(db, 'u', 'u') as BibleModule
    expect(m).toBeInstanceOf(BibleModule)
    expect(m.info.title).toBe('Reina-Valera 1862')
    const v = m.chapter(43, 3)
    expect(v.map((r) => r.verse)).toEqual([16, 17])
    expect(v[0].html).toContain('<i>unigénito</i>')
    expect(v[0].html).not.toContain('<br/>para')
    expect(m.plain(verseKey(43, 3, 16), verseKey(43, 3, 17))).toMatch(/unigénito.*para que todo aquel.*Porque no envió Dios su Hijo/s)
  })

  it('abre un diccionario .dcti', async () => {
    const SQL = await initSqlJs()
    const db = new SQL.Database()
    db.run(`CREATE TABLE Details (Title TEXT)`)
    db.run(`INSERT INTO Details VALUES ('Vine')`)
    db.run(`CREATE TABLE Dictionary (Topic NVARCHAR(100), Definition TEXT)`)
    db.run(`INSERT INTO Dictionary VALUES ('AMOR', '<p><b>agapao</b> — amar</p>')`)
    const m = openModule(db, 'd', 'd') as DictionaryModule
    expect(m).toBeInstanceOf(DictionaryModule)
    expect(m.topics('am')).toEqual(['AMOR'])
  })
})

describe('libros de e-Sword (.refi, .refx)', () => {
  const libro = async (content: unknown = '<p>Texto</p>') => {
    const SQL = await initSqlJs()
    const db = new SQL.Database()
    db.run(`CREATE TABLE Details (Title NVARCHAR(255), Abbreviation NVARCHAR(50), Information TEXT, Version INT)`)
    db.run(`INSERT INTO Details VALUES ('La Biblia de Estudio', 'BE', '<p>Edición digital</p>', 4)`)
    db.run(`CREATE TABLE Reference (Chapter NVARCHAR(100), Content TEXT)`)
    db.run(`INSERT INTO Reference VALUES ('Introducción', ?)`, [content as string])
    db.run(`INSERT INTO Reference VALUES ('Cómo estudiar la Biblia', '<p>Lee <ref>Hch 17:11</ref> y Gén_1:1-31; Éxo_2:1</p><table><tr><td>a</td></tr></table>')`)
    db.run(`INSERT INTO Reference VALUES ('Tablas', '<p>Fin</p>')`)
    return db
  }

  it('lee el índice y cada capítulo con sus vecinos', async () => {
    const m = openModule(await libro(), 'b', 'b') as BookModule
    expect(m).toBeInstanceOf(BookModule)
    expect(m.info.kind).toBe('book')
    expect(m.info.title).toBe('La Biblia de Estudio')
    expect(m.toc().map((s) => s.title)).toEqual(['Introducción', 'Cómo estudiar la Biblia', 'Tablas'])
    const first = m.page()!
    expect(first).toMatchObject({ title: 'Introducción', prev: null })
    const second = m.page(first.next!)!
    expect(second.title).toBe('Cómo estudiar la Biblia')
    expect(second.html).toContain('<span class="ref">Hch 17:11</span>')
    expect(second.html).toContain('<span class="ref">Gén 1:1-31</span>')
    expect(second.html).toContain('<span class="ref">Éxo 2:1</span>')
    expect(second.html).toContain('<table><tr><td>a</td></tr></table>')
    expect(m.page(second.next!)!.next).toBeNull()
    expect(m.page(999)!.title).toBe('Introducción') // si no existe, el primero
  })

  it('avisa si el libro viene comprimido', async () => {
    const db = await libro(new Uint8Array([0x78, 0x9c, 1, 2]))
    expect(() => openModule(db, 'b', 'b')).toThrow(/comprimido/)
  })
})
