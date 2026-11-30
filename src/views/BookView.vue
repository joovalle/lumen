<script setup lang="ts">
import { computed, nextTick, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { ArrowLeft, ChevronLeft, ChevronRight, LoaderCircle } from 'lucide-vue-next'
import { bookByNumber } from '@/core/canon'
import { engine } from '@/core/engine/client'
import type { BookPage, BookSection } from '@/core/engine/modules'
import { parseReference } from '@/core/reference'
import { toast } from '@/composables/toast'
import { useLibrary } from '@/stores/library'

/** Lector de libros de e-Sword: un capítulo a la vez, con índice y citas que abren la Biblia. */
const route = useRoute()
const router = useRouter()
const library = useLibrary()
const { t } = useI18n()

const id = computed(() => String(route.params.id ?? ''))
const mod = computed(() => library.get(id.value))
const toc = shallowRef<BookSection[]>([])
const page = shallowRef<BookPage | null>(null)
const loading = ref(true)
const failed = ref('')
const tocFor = new Map<string, BookSection[]>()

// Recuerda en qué capítulo quedó cada libro (solo en este dispositivo)
const KEY = 'lumen.books'
const remembered = (): Record<string, number> => {
  try { return JSON.parse(localStorage.getItem(KEY) ?? '{}') } catch { return {} }
}
function remember(book: string, i: number) {
  try { localStorage.setItem(KEY, JSON.stringify({ ...remembered(), [book]: i })) } catch { /* sin almacenamiento */ }
}

watch(
  [id, () => route.params.i, () => library.installed.length],
  async ([book, raw]) => {
    if (!library.get(book)) {
      loading.value = !library.installed.length
      return
    }
    loading.value = true
    failed.value = ''
    try {
      await library.ensureOpen(book)
      toc.value = tocFor.get(book) ?? (await engine().bookToc(book))
      tocFor.set(book, toc.value)
      const wanted = raw ? Number(raw) : remembered()[book]
      page.value = await engine().bookPage(book, Number.isFinite(wanted) ? wanted : undefined)
      if (page.value) remember(book, page.value.i)
      await nextTick()
      window.scrollTo({ top: 0 })
    } catch (e) {
      failed.value = (e as Error).message
    } finally {
      loading.value = false
    }
  },
  { immediate: true },
)

const position = computed(() => (page.value ? toc.value.findIndex((s) => s.i === page.value!.i) + 1 : 0))
const titleOf = (i: number | null) => toc.value.find((s) => s.i === i)?.title ?? ''

function open(i: number | null) {
  if (i !== null) void router.push({ name: 'book', params: { id: id.value, i } })
}

/** Toca una cita («Jn 3:16-18», «Gén 1:1-31») → abre ese pasaje en la Biblia. */
function onClick(e: MouseEvent) {
  const el = (e.target as HTMLElement | null)?.closest<HTMLElement>('.ref')
  if (!el) return
  const text = (el.textContent ?? '').split(/[;,]/)[0].trim()
  const p = parseReference(text)
  const b = p && bookByNumber(p.book)
  if (!p || !b) {
    toast(t('books.badRef', { ref: text }), 'error')
    return
  }
  const query: Record<string, number> = {}
  if (p.verse) query.v = p.verse
  if (p.verse && p.verseEnd) query.to = p.verseEnd
  void router.push({ name: 'read', params: { book: b.osis, chapter: p.chapter }, query })
}
</script>

<template>
  <div class="page narrow book">
    <RouterLink to="/books" class="back"><ArrowLeft /> {{ $t('books.title') }}</RouterLink>

    <div v-if="!mod && !loading" class="empty">
      <p>{{ $t('books.notFound') }}</p>
      <RouterLink to="/books" class="btn">{{ $t('books.title') }}</RouterLink>
    </div>

    <template v-else>
      <header>
        <p class="eyebrow">{{ mod?.info.abbreviation }}</p>
        <h1 class="page-title">{{ mod?.info.title }}</h1>
      </header>

      <nav v-if="toc.length" class="bar" :aria-label="$t('books.contents')">
        <button class="icon-btn" :disabled="!page?.prev" :title="$t('books.prev')" :aria-label="$t('books.prev')" @click="open(page?.prev ?? null)"><ChevronLeft /></button>
        <select class="input select" :value="page?.i" :aria-label="$t('books.contents')" @change="open(Number(($event.target as HTMLSelectElement).value))">
          <option v-for="(s, n) in toc" :key="s.i" :value="s.i">{{ n + 1 }}. {{ s.title }}</option>
        </select>
        <button class="icon-btn" :disabled="!page?.next" :title="$t('books.next')" :aria-label="$t('books.next')" @click="open(page?.next ?? null)"><ChevronRight /></button>
      </nav>

      <div v-if="loading" class="empty"><LoaderCircle class="spin" /></div>
      <p v-else-if="failed" class="empty error">{{ failed }}</p>
      <template v-else-if="page">
        <p class="where">{{ $t('books.position', { n: position, total: toc.length }) }}</p>
        <h2 class="chapter-title">{{ page.title }}</h2>
        <!-- eslint-disable-next-line vue/no-v-html -- HTML ya saneado por el motor -->
        <article class="book-html" @click="onClick" v-html="page.html" />

        <footer class="pager">
          <button v-if="page.prev" class="btn" @click="open(page.prev)"><ChevronLeft /> <span>{{ titleOf(page.prev) }}</span></button>
          <span v-else />
          <button v-if="page.next" class="btn btn-primary" @click="open(page.next)"><span>{{ titleOf(page.next) }}</span> <ChevronRight /></button>
        </footer>
      </template>
    </template>
  </div>
</template>

<style scoped>
.back { display: inline-flex; align-items: center; gap: 6px; color: var(--text-2); text-decoration: none; font-size: 14px; font-weight: 600; margin-bottom: 14px; }
.back svg { width: 16px; height: 16px; }
.bar {
  position: sticky; top: 0; z-index: 5; display: grid; grid-template-columns: auto 1fr auto; gap: 8px; align-items: center;
  margin: 18px -4px 0; padding: 10px 4px; background: var(--bg);
}
.bar .select { margin: 0; min-width: 0; }
.where { margin-top: 22px; color: var(--text-3); font-size: 13px; }
.chapter-title { font-family: var(--font-serif); font-size: clamp(24px, 4vw, 30px); font-weight: 600; line-height: 1.2; margin: 4px 0 18px; }
.book-html { font-family: var(--font-serif); font-size: var(--read-size); line-height: var(--read-leading); color: var(--text); overflow-wrap: break-word; }
.book-html :deep(p) { margin: 0 0 0.75em; }
.book-html :deep(table) {
  display: block; max-width: 100%; overflow-x: auto; border-collapse: collapse; margin: 0 0 1.2em;
  font-family: var(--font-ui); font-size: 0.8em; line-height: 1.4;
}
.book-html :deep(td), .book-html :deep(th) { border: 1px solid var(--border); padding: 6px 8px; vertical-align: top; min-width: 70px; }
.book-html :deep(td p) { margin: 0; }
.book-html :deep(.ref) {
  color: var(--accent); font-weight: 600; cursor: pointer; text-decoration: underline;
  text-decoration-color: color-mix(in srgb, var(--accent) 35%, transparent); text-underline-offset: 3px;
}
.book-html :deep(.ref:hover) { text-decoration-color: var(--accent); }
.pager { display: flex; justify-content: space-between; gap: 12px; margin: 36px 0 20px; }
.pager .btn { max-width: 48%; }
.pager .btn span { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.empty { display: grid; justify-items: center; gap: 12px; padding: 40px 0; color: var(--text-2); }
.error { color: var(--danger, #b03a2e); }
</style>
