<script setup lang="ts">
import { computed } from 'vue'
import type { Container } from '../api/api'
import { ago, cpuText, memText } from '../lib/format'
import Icon from '../ui/Icon.vue'
import { containerNote, isOn } from './project'

const props = defineProps<{ containers: Container[] }>()
const emit = defineEmits<{ logs: [name: string] }>()
/** The ones that are off come first. */
const rows = computed(() => [...props.containers].sort((a, b) => Number(isOn(a)) - Number(isOn(b))))
</script>

<template>
  <div class="table-wrap" tabindex="0" role="region" aria-label="Containers">
    <table>
      <thead><tr><th>Container</th><th class="end">CPU</th><th class="end">Memory</th><th>For</th><th><span class="sr-only">Logs</span></th></tr></thead>
      <tbody>
        <tr v-for="item in rows" :key="item.name">
          <td><span class="state" :data-tone="isOn(item) ? 'ok' : 'fail'"><span class="name">{{ item.name }}</span></span><p v-if="!isOn(item)" class="muted small note">{{ containerNote(item) }}</p></td>
          <td class="end">{{ cpuText(item.cpu) }}</td>
          <td class="end">{{ memText(item.mem) }}</td>
          <td class="time">{{ ago(Date.parse(item.since ?? '')) }}</td>
          <td class="act"><button class="icon-button row-open" type="button" :aria-label="`Logs of ${item.name}`" title="Logs" @click="emit('logs', item.name)"><Icon name="logs" /></button></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>

<style scoped>
td { vertical-align: middle; }
.end { text-align: end; white-space: nowrap; }
.time { white-space: nowrap; }
.act { width: 48px; padding: 4px 8px; }
.name { color: var(--text); font-size: 13px; overflow-wrap: anywhere; }
.note { padding-inline-start: 13px; }
@media (max-width: 767px) {
  th, td { padding-inline: 8px; }
  .act { padding: 0; }
}
</style>
