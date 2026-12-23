<script setup lang="ts">
import type { HubEvent } from '../api/api'
import { clock } from '../lib/format'

/** `link`: each line opens its service. */
defineProps<{ events: HubEvent[]; link?: boolean }>()

function when(at: number) {
  const date = new Date(at * 1000)
  const today = date.toDateString() === new Date().toDateString()
  return (today ? '' : date.toLocaleDateString([], { month: 'short', day: 'numeric' }) + ' ') + clock(+date)
}
</script>

<template>
  <ol v-if="events.length" class="list-group">
    <li v-for="(event, i) in events" :key="`${event.at}-${i}`">
      <component :is="link ? 'RouterLink' : 'div'" class="event" :to="link ? `/services/${event.service}` : undefined">
        <time class="muted small number">{{ when(event.at) }}</time>
        <span class="state" :data-tone="event.tone"><span>{{ event.text }}</span></span>
      </component>
    </li>
  </ol>
  <p v-else class="muted">Nothing changed since the hub started to watch.</p>
</template>

<style scoped>
.event { display: flex; align-items: baseline; gap: 12px; width: 100%; }
time { flex: none; min-width: 88px; }
.state { align-items: baseline; font-size: 13px; }
.state span { color: var(--text); overflow-wrap: anywhere; }
</style>
