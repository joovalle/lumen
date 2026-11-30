<script setup lang="ts">
import { BookMarked, BookOpen, ExternalLink, FileDown, FolderDown, Library, ScrollText, ShieldCheck, Upload } from 'lucide-vue-next'
import { APP } from '@/config'

/** Espacio para encontrar más módulos de e-Sword y cargarlos en Lumen. */
const host = (() => {
  try { return new URL(APP.resources.url).hostname.replace(/^www\./, '') } catch { return '' }
})()
const steps = [
  { icon: FileDown, title: 'resources.step1', text: 'resources.step1Text' },
  { icon: Upload, title: 'resources.step2', text: 'resources.step2Text' },
  { icon: BookOpen, title: 'resources.step3', text: 'resources.step3Text' },
]
const kinds = [
  { icon: BookOpen, ext: '.bblx · .bbli', label: 'resources.kindBible' },
  { icon: ScrollText, ext: '.cmtx · .cmti', label: 'resources.kindCommentary' },
  { icon: Library, ext: '.dctx · .dcti', label: 'resources.kindDictionary' },
  { icon: BookMarked, ext: '.refx · .refi', label: 'resources.kindBook' },
]
</script>

<template>
  <div class="page narrow">
    <header>
      <h1 class="page-title">{{ $t('resources.title') }}</h1>
      <p class="page-sub">{{ $t('resources.subtitle') }}</p>
    </header>

    <a class="hero card" :href="APP.resources.url" target="_blank" rel="noopener">
      <span class="hero-icon"><FolderDown /></span>
      <span class="hero-text">
        <strong>{{ $t('resources.open', { name: APP.resources.name }) }}</strong>
        <small>{{ host }}</small>
      </span>
      <ExternalLink class="go" />
    </a>

    <div class="kinds">
      <span v-for="k in kinds" :key="k.ext" class="kind">
        <component :is="k.icon" /> {{ $t(k.label) }} <em>{{ k.ext }}</em>
      </span>
    </div>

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

    <p class="legal"><ShieldCheck /> {{ $t('resources.legal', { name: APP.resources.name }) }}</p>
  </div>
</template>

<style scoped>
.hero {
  display: flex; align-items: center; gap: 16px; margin-top: 28px; padding: 20px 22px;
  color: var(--text); text-decoration: none; transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease);
}
.hero:hover { transform: translateY(-1px); box-shadow: var(--shadow-m); }
.hero-icon { display: grid; place-items: center; width: 52px; height: 52px; flex: none; border-radius: 16px; background: var(--accent); color: var(--accent-contrast); }
.hero-icon svg { width: 26px; height: 26px; }
.hero-text { display: grid; gap: 3px; flex: 1; min-width: 0; }
.hero-text strong { font-size: 17px; font-weight: 650; }
.hero-text small { color: var(--text-3); font-size: 13px; overflow-wrap: anywhere; }
.go { width: 20px; height: 20px; color: var(--accent); flex: none; }
.kinds { display: flex; flex-wrap: wrap; gap: 8px; margin-top: 14px; }
.kind { display: inline-flex; align-items: center; gap: 6px; padding: 7px 12px; border-radius: 999px; background: var(--surface); color: var(--text-2); font-size: 13px; font-weight: 600; }
.kind svg { width: 15px; height: 15px; color: var(--accent); }
.kind em { font-style: normal; color: var(--text-3); font-weight: 500; }
.steps { list-style: none; margin: 0 0 20px; padding: 0; display: grid; gap: 14px; }
.step { display: flex; gap: 14px; align-items: flex-start; }
.num { display: grid; place-items: center; width: 30px; height: 30px; flex: none; border-radius: 50%; background: var(--accent-soft); color: var(--accent); font-weight: 700; font-size: 14px; }
.step strong { font-weight: 650; }
.step p { color: var(--text-2); font-size: 14.5px; margin-top: 2px; }
.legal { display: flex; gap: 8px; align-items: flex-start; margin-top: 32px; color: var(--text-3); font-size: 13px; }
.legal svg { width: 16px; height: 16px; flex: none; margin-top: 1px; }
</style>
