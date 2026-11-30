/**
 * Catálogo de recursos de e-Sword (src/data/resources.json, generado con
 * scripts/build-resources.py). Solo las obras libres o compartidas gratis por
 * su autor traen enlace de descarga.
 */
import { normalize } from './reference'

export type ResourceKind = 'bible' | 'commentary' | 'dictionary' | 'book' | 'lexicon'
export type Rights = 'free' | 'author' | 'rights' | 'unknown'
export interface Resource {
  /** Título */ t: string
  /** Tipo */ k: ResourceKind
  /** Extensión del archivo */ x: string
  mb: number
  /** ¿Se abre en Lumen? */ l: 'yes' | 'no' | 'locked'
  /** Derechos */ r: Rights
  /** Motivo de la clasificación */ why: string
  /** Enlace de descarga (solo libres o del autor) */ url?: string
}
export interface ResourceFilter { q: string; kind: ResourceKind | 'all'; access: 'all' | 'download' | 'rights' }

export const RESOURCE_KINDS: ResourceKind[] = ['bible', 'commentary', 'dictionary', 'book', 'lexicon']
export const canDownload = (r: Resource) => (r.r === 'free' || r.r === 'author') && !!r.url

/** Filtra por tipo, por acceso y por palabras (sin acentos ni mayúsculas, en cualquier orden). */
export function filterResources(items: Resource[], f: ResourceFilter): Resource[] {
  const words = normalize(f.q).split(' ').filter(Boolean)
  return items.filter((r) => {
    if (f.kind !== 'all' && r.k !== f.kind) return false
    if (f.access === 'download' && !canDownload(r)) return false
    if (f.access === 'rights' && canDownload(r)) return false
    if (!words.length) return true
    const hay = normalize(`${r.t} ${r.x}`)
    return words.every((w) => hay.includes(w))
  })
}

/** Cuántas obras hay de cada tipo con los demás filtros aplicados. */
export function countByKind(items: Resource[], f: ResourceFilter): Record<ResourceKind | 'all', number> {
  const base = filterResources(items, { ...f, kind: 'all' })
  const out = { all: base.length } as Record<ResourceKind | 'all', number>
  for (const k of RESOURCE_KINDS) out[k] = base.filter((r) => r.k === k).length
  return out
}
