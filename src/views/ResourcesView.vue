<script setup lang="ts">
import { computed, onMounted, reactive, ref, shallowRef } from 'vue'
import {
  BookA, BookMarked, BookOpen, Download, ExternalLink, FileDown, Languages, LoaderCircle, ScrollText, Search, ShieldCheck, Upload,
} from 'lucide-vue-next'
import {
  RESOURCE_KINDS, canDownload, countByKind, filterResources, type Resource, type ResourceFilter, type ResourceKind,
} from '@/core/resources'

/**
 * Índice de recursos de e-Sword. La iglesia no aloja archivos: solo se enlazan
 * las obras libres o las que su autor comparte gratis; las que tienen derechos
 * se listan sin enlace, para que cada persona sepa que existen y decida.
 */
const items = shallowRef<Resource[]>([])
const source = ref('')
const failed = ref(false)
onMounted(async () => {
  try {
    const data = (await import('@/data/resources.json')).default
    items.value = data.items as Resource[]
    source.value = data.source
  } catch {
    failed.value = true
  }
})

const filter = reactive<ResourceFilter>({ q: '', kind: 'all', access: 'all' })
const PAGE = 40
const shown = ref(PAGE)
const results = computed(() => filterResources(items.value, filter))
const counts = computed(() => countByKind(items.value, filter))
const visible = computed(() => results.value.slice(0, shown.value))
const downloadable = computed(() => items.value.filter(canDownload).length)

function set<K extends keyof ResourceFilter>(key: K, value: ResourceFilter[K]) {
  filter[key] = value
  shown.value = PAGE
}

const kindIcon: Record<ResourceKind, unknown> = { bible: BookOpen, commentary: ScrollText, dictionary: BookA, book: BookMarked, lexicon: Languages }
const steps = [
  { icon: FileDown, title: 'resources.step1', text: 'resources.step1Text' },
  { icon: Upload, title: 'resources.step2', text: 'resources.step2Text' },
  { icon: BookOpen, title: 'resources.step3', text: 'resources.step3Text' },
]
</script>

<template>
  <div class="page narrow">
    <header>
      <h1 class="page-title">{{ $t('resources.title') }}</h1>
      <p class="page-sub">{{ $t('resources.subtitle') }}</p>
    </header>

    <section class="notice card">
      <ShieldCheck class="notice-icon" />
      <div>
        <h2>{{ $t('resources.noticeTitle') }}</h2>
        <p>{{ $t('resources.noticeText') }}</p>
        <ul class="legend">
          <li><span class="badge free">{{ $t('resources.rights.free') }}</span> {{ $t('resources.rightsHint.free') }}</li>
          <li><span class="badge author">{{ $t('resources.rights.author') }}</span> {{ $t('resources.rightsHint.author') }}</li>
          <li><span class="badge rights">{{ $t('resources.rights.rights') }}</span> {{ $t('resources.rightsHint.rights') }}</li>
          <li><span class="badge unknown">{{ $t('resources.rights.unknown') }}</span> {{ $t('resources.rightsHint.unknown') }}</li>
        </ul>
      </div>
    </section>

    <section class="catalog">
      <label class="search">
        <Search />
        <input
          :value="filter.q" type="search" class="input" :placeholder="$t('resources.search')" :aria-label="$t('resources.search')"
          @input="set('q', ($event.target as HTMLInputElement).value)"
        >
      </label>

      <div class="chips" role="group" :aria-label="$t('resources.kindLabel')">
        <button class="chip" :aria-pressed="filter.kind === 'all'" @click="set('kind', 'all')">{{ $t('resources.kinds.all') }} <em>{{ counts.all }}</em></button>
        <button
          v-for="k in RESOURCE_KINDS" :key="k" class="chip" :aria-pressed="filter.kind === k" :disabled="!counts[k] && filter.kind !== k"
          @click="set('kind', k)"
        >
          {{ $t(`resources.kinds.${k}`) }} <em>{{ counts[k] }}</em>
        </button>
      </div>

      <div class="segmented" role="group" :aria-label="$t('resources.accessLabel')">
        <button v-for="a in (['all', 'download', 'rights'] as const)" :key="a" :aria-pressed="filter.access === a" @click="set('access', a)">
          {{ $t(`resources.access.${a}`, { n: downloadable }) }}
        </button>
      </div>

      <div v-if="!items.length && !failed" class="empty"><LoaderCircle class="spin" /></div>
      <p v-else-if="failed" class="empty">{{ $t('resources.loadError') }}</p>
      <template v-else>
        <p class="count">{{ $t('resources.count', { n: results.length }) }}</p>
        <p v-if="!results.length" class="empty">{{ $t('resources.none') }}</p>
        <ul class="list">
          <li v-for="r in visible" :key="r.t + r.x" class="item">
            <span class="kind-icon" :class="r.k"><component :is="kindIcon[r.k]" /></span>
            <div class="body">
              <h3>{{ r.t }}</h3>
              <p class="meta">
                <span>{{ $t(`resources.kind.${r.k}`) }} · {{ r.x }}</span>
                <span v-if="r.mb">{{ r.mb.toLocaleString() }} MB</span>
                <span class="lumen" :class="r.l">{{ $t(`resources.lumen.${r.l}`) }}</span>
              </p>
              <p class="why"><span class="badge" :class="r.r">{{ $t(`resources.rights.${r.r}`) }}</span> {{ r.why }}</p>
            </div>
            <a v-if="canDownload(r)" class="btn btn-sm btn-primary get" :href="r.url" target="_blank" rel="noopener noreferrer">
              <Download /> {{ $t('resources.download') }}
            </a>
          </li>
        </ul>
        <button v-if="results.length > shown" class="btn more" @click="shown += PAGE * 2">
          {{ $t('resources.more', { n: results.length - shown }) }}
        </button>
      </template>
    </section>

    <section class="section">
      <h2 class="section-title">{{ $t('resources.how') }}</h2>
      <ol class="steps">
        <li v-for="(s, i) in steps" :key="s.title" class="step">
          <span class="num">{{ i + 1 }}</span>
          <div>
            <strong>{{ $t(s.title) }}</strong>
            <p>{{ $t(s.text) }}</p>
          </div>
        </li>
      </ol>
      <RouterLink to="/library" class="btn btn-primary"><Upload /> {{ $t('resources.toLibrary') }}</RouterLink>
    </section>

    <a class="esword card" href="https://www.e-sword.net/" target="_blank" rel="noopener">
      <span><strong>{{ $t('resources.eswordTitle') }}</strong><small>{{ $t('resources.eswordText') }}</small></span>
      <ExternalLink />
    </a>

    <p class="credit">{{ $t('resources.credit', { name: source || 'Publicaciones JBS' }) }}</p>
  </div>
</template>

<style scoped>
.notice { display: flex; gap: 14px; align-items: flex-start; margin-top: 24px; padding: 18px 18px 16px; }
.notice-icon { width: 24px; height: 24px; flex: none; color: var(--accent); margin-top: 2px; }
.notice h2 { font-size: 16px; font-weight: 700; }
.notice p { color: var(--text-2); font-size: 14.5px; margin-top: 4px; }
.legend { list-style: none; margin: 12px 0 0; padding: 0; display: grid; gap: 6px; font-size: 13.5px; color: var(--text-2); }
.badge { display: inline-block; padding: 1px 8px; border-radius: 999px; font-size: 12px; font-weight: 700; white-space: nowrap; }
.badge.free { background: rgba(46, 125, 50, 0.13); color: #2e7d32; }
.badge.author { background: rgba(29, 95, 168, 0.12); color: #1d5fa8; }
.badge.rights { background: rgba(176, 58, 46, 0.12); color: #a2372b; }
.badge.unknown { background: rgba(161, 92, 0, 0.13); color: #8a5300; }
:global([data-theme='dark']) .badge.free { color: #8fd694; }
:global([data-theme='dark']) .badge.author { color: #8ab8f0; }
:global([data-theme='dark']) .badge.rights { color: #f0a097; }
:global([data-theme='dark']) .badge.unknown { color: #e8b66a; }

.catalog { margin-top: 28px; }
.search { position: relative; display: block; }
.search svg { position: absolute; left: 14px; top: 50%; width: 18px; height: 18px; transform: translateY(-50%); color: var(--text-3); pointer-events: none; }
.search .input { width: 100%; padding-left: 42px; }
.chips { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 12px; }
.chip { flex: none; display: inline-flex; gap: 6px; align-items: center; padding: 7px 12px; border: 1px solid var(--border); border-radius: 999px; background: var(--surface); color: var(--text-2); font: inherit; font-size: 13.5px; font-weight: 600; cursor: pointer; }
.chip em { font-style: normal; color: var(--text-3); font-weight: 500; }
.chip[aria-pressed='true'] { background: var(--accent); border-color: var(--accent); color: var(--accent-contrast); }
.chip[aria-pressed='true'] em { color: inherit; opacity: 0.8; }
.chip:disabled { opacity: 0.45; cursor: default; }
.segmented { display: grid; grid-template-columns: repeat(3, 1fr); gap: 4px; margin-top: 10px; padding: 4px; border-radius: 12px; background: var(--surface); }
.segmented button { border: 0; border-radius: 9px; padding: 8px 6px; background: transparent; color: var(--text-2); font: inherit; font-size: 13px; font-weight: 600; cursor: pointer; }
.segmented button[aria-pressed='true'] { background: var(--bg); color: var(--text); box-shadow: var(--shadow-s, 0 1px 3px rgba(0, 0, 0, 0.12)); }
.count { margin: 14px 2px 6px; color: var(--text-3); font-size: 13px; }
.list { list-style: none; margin: 0; padding: 0; }
.item { display: grid; grid-template-columns: 36px 1fr auto; gap: 12px; align-items: start; padding: 14px 2px; border-bottom: 1px solid var(--border); }
.kind-icon { display: grid; place-items: center; width: 36px; height: 36px; border-radius: 11px; background: var(--accent-soft); color: var(--accent); }
.kind-icon svg { width: 18px; height: 18px; }
.kind-icon.commentary { background: rgba(93, 138, 90, 0.14); color: var(--cat-poetry); }
.kind-icon.dictionary { background: rgba(74, 122, 150, 0.14); color: var(--cat-major-prophets); }
.kind-icon.book { background: rgba(176, 108, 60, 0.14); color: var(--cat-history, var(--accent)); }
.kind-icon.lexicon { background: rgba(122, 90, 160, 0.14); color: var(--cat-pauline); }
.body { min-width: 0; }
.body h3 { font-family: var(--font-serif); font-size: 16.5px; font-weight: 600; line-height: 1.3; }
.meta { display: flex; flex-wrap: wrap; gap: 2px 12px; margin-top: 3px; color: var(--text-3); font-size: 12.5px; }
.lumen.yes { color: #2e7d32; font-weight: 600; }
.lumen.locked { color: #a2372b; }
.why { margin-top: 6px; color: var(--text-2); font-size: 12.5px; line-height: 1.45; }
.get { align-self: center; }
.get svg { width: 15px; height: 15px; }
.more { width: 100%; margin-top: 14px; justify-content: center; }
.empty { display: grid; justify-items: center; padding: 28px 0; color: var(--text-2); }

.steps { list-style: none; margin: 0 0 20px; padding: 0; display: grid; gap: 14px; }
.step { display: flex; gap: 14px; align-items: flex-start; }
.num { display: grid; place-items: center; width: 30px; height: 30px; flex: none; border-radius: 50%; background: var(--accent-soft); color: var(--accent); font-weight: 700; font-size: 14px; }
.step strong { font-weight: 650; }
.step p { color: var(--text-2); font-size: 14.5px; margin-top: 2px; }
.esword { display: flex; align-items: center; gap: 12px; margin-top: 28px; padding: 16px 18px; color: var(--text); text-decoration: none; }
.esword span { display: grid; gap: 2px; flex: 1; }
.esword small { color: var(--text-2); font-size: 13.5px; }
.esword svg { width: 18px; height: 18px; color: var(--accent); flex: none; }
.credit { margin: 22px 0 8px; color: var(--text-3); font-size: 12.5px; }

@media (max-width: 560px) {
  .item { grid-template-columns: 32px 1fr; }
  .kind-icon { width: 32px; height: 32px; }
  .get { grid-column: 2; justify-self: start; margin-top: 2px; }
}
</style>
