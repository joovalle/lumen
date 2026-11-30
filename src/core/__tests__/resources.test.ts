import { describe, expect, it } from 'vitest'
import data from '../../data/resources.json'
import { canDownload, countByKind, filterResources, type Resource } from '../resources'

const items = data.items as Resource[]
const all = { q: '', kind: 'all' as const, access: 'all' as const }

describe('catálogo de recursos', () => {
  it('solo las obras libres o del autor llevan enlace', () => {
    expect(items.length).toBeGreaterThan(600)
    for (const r of items) {
      if (r.r === 'rights' || r.r === 'unknown') expect(r.url, r.t).toBeUndefined()
      if (r.r === 'free') expect(r.url, r.t).toMatch(/^https:\/\/www\.mediafire\.com\//)
    }
    expect(items.find((r) => r.t === 'Reina-Valera 1960')).toMatchObject({ r: 'rights', l: 'yes' })
    expect(canDownload(items.find((r) => r.t === 'Reina-Valera 1909')!)).toBe(true)
  })

  it('busca sin acentos y filtra por tipo y acceso', () => {
    expect(filterResources(items, { ...all, q: 'reina valera 1909' }).map((r) => r.t)).toContain('Reina-Valera 1909')
    expect(filterResources(items, { ...all, q: 'TEOLOGIA sistematica' }).length).toBeGreaterThan(2)
    const libres = filterResources(items, { ...all, access: 'download' })
    expect(libres.every(canDownload)).toBe(true)
    expect(filterResources(items, { ...all, access: 'rights' }).some(canDownload)).toBe(false)
    const bibles = filterResources(items, { ...all, kind: 'bible' })
    expect(bibles.every((r) => r.k === 'bible')).toBe(true)
    const c = countByKind(items, { ...all, access: 'download' })
    expect(c.all).toBe(libres.length)
    expect(c.bible + c.commentary + c.dictionary + c.book + c.lexicon).toBe(c.all)
  })
})
