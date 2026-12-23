<script setup lang="ts">
import { computed } from 'vue'
import type { Tone } from '../api/api'
import { clock } from '../lib/format'

const SLOT_MS = 1_800_000
const WORDS = { ok: 'answering', part: 'degraded', fail: 'down' }

const props = defineProps<{ day?: (Tone | null)[]; start?: number; tall?: boolean }>()
const parts = computed(() => props.day ?? Array<null>(48).fill(null))
const label = computed(() => {
  const count = (tone: Tone) => parts.value.filter((part) => part === tone).length / 2
  return parts.value.some(Boolean) ? `Last 24 hours: ${count('fail')} h with failures, ${count('part')} h degraded` : 'Last 24 hours: nothing recorded yet'
})
const title = (part: Tone | null, i: number) => `${clock((props.start ?? 0) * 1000 + i * SLOT_MS)} ${part ? WORDS[part] : 'not recorded'}`
</script>

<template>
  <div class="day-bar" :class="{ tall }" role="img" :aria-label="label">
    <i v-for="(part, i) in parts" :key="i" :data-tone="part ?? undefined" :title="title(part, i)" />
  </div>
</template>

<style scoped>
.day-bar { display: flex; gap: 2px; min-width: 0; height: 16px; }
.day-bar.tall { height: 28px; }
i { flex: 1; min-width: 1px; border-radius: 1px; background: var(--line); }
i[data-tone] { background: var(--tone); }
i[data-tone=ok] { background: color-mix(in srgb, var(--tone) 38%, transparent); }
</style>
