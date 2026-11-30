<script setup lang="ts">
import { BookMarked, ChevronRight, FolderDown, Upload } from 'lucide-vue-next'
import { useLibrary } from '@/stores/library'

/** Libros de estudio importados de e-Sword (.refx, .refi). */
const library = useLibrary()
</script>

<template>
  <div class="page narrow">
    <header>
      <h1 class="page-title">{{ $t('books.title') }}</h1>
      <p class="page-sub">{{ $t('books.subtitle') }}</p>
    </header>

    <div v-if="!library.books.length" class="empty card">
      <BookMarked class="big" />
      <p>{{ $t('books.empty') }}</p>
      <div class="actions">
        <RouterLink to="/library" class="btn btn-primary"><Upload /> {{ $t('books.import') }}</RouterLink>
        <RouterLink to="/resources" class="btn"><FolderDown /> {{ $t('library.findMore') }}</RouterLink>
      </div>
    </div>

    <ul v-else class="list">
      <li v-for="b in library.books" :key="b.id">
        <RouterLink :to="`/books/${b.id}`" class="book card">
          <span class="icon"><BookMarked /></span>
          <span class="text">
            <strong>{{ b.info.title }}</strong>
            <small>{{ b.info.abbreviation }}</small>
          </span>
          <ChevronRight class="go" />
        </RouterLink>
      </li>
    </ul>
  </div>
</template>

<style scoped>
.list { list-style: none; margin: 28px 0 0; padding: 0; display: grid; gap: 10px; }
.book { display: flex; align-items: center; gap: 14px; padding: 16px 18px; color: var(--text); text-decoration: none; transition: transform var(--dur) var(--ease), box-shadow var(--dur) var(--ease); }
.book:hover { transform: translateY(-1px); box-shadow: var(--shadow-m); }
.icon { display: grid; place-items: center; width: 44px; height: 44px; flex: none; border-radius: 13px; background: rgba(150, 102, 28, 0.13); color: var(--accent); }
.icon svg { width: 22px; height: 22px; }
.text { display: grid; gap: 2px; flex: 1; min-width: 0; }
.text strong { font-family: var(--font-serif); font-size: 17.5px; font-weight: 600; }
.text small { color: var(--text-3); font-size: 13px; }
.go { width: 20px; height: 20px; color: var(--text-3); flex: none; }
.empty { margin-top: 28px; padding: 32px 22px; text-align: center; display: grid; justify-items: center; gap: 12px; color: var(--text-2); }
.empty .big { width: 36px; height: 36px; color: var(--accent); }
.actions { display: flex; flex-wrap: wrap; gap: 10px; justify-content: center; }
</style>
