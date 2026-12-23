<script setup lang="ts">
import { ref } from 'vue'
import type { Found } from '../api/api'
import Icon from '../ui/Icon.vue'
import { press } from '../ui/usePress'
import { hostOf } from './service'

const props = defineProps<{ found: Found; add: () => Promise<void> }>()
const button = ref<HTMLButtonElement>()
const run = () => press(button.value!, props.add, { lazy: true, tip: 'Added' })
</script>

<template>
  <article class="tile">
    <div class="tile-text">
      <h3 :title="found.name">{{ found.name }}</h3>
      <p class="muted small">{{ hostOf(found.url) }}</p>
      <p class="row foot">
        <span class="state" :data-tone="found.healthy ? 'ok' : undefined">{{ found.healthy ? 'Answers /health' : found.state === 'running' ? 'No /health' : 'Stopped' }}</span>
        <span class="muted small">{{ found.kind === 'compose' ? `Compose, ${found.members.length} containers` : 'Container' }}</span>
      </p>
    </div>
    <span v-if="found.added" class="badge positive">Added</span>
    <button v-else ref="button" class="icon-button" type="button" :aria-label="`Add ${found.name}`" title="Add" @click="run"><Icon name="plus" /></button>
  </article>
</template>

<style scoped>
.tile { align-items: flex-start; padding: 14px 8px 14px 16px; background: var(--surface); }
.tile:hover { border-color: var(--line); background: var(--surface); }
h3 { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.foot { gap: 16px; margin-top: 10px; }
.badge { margin-inline-end: 8px; }
</style>
