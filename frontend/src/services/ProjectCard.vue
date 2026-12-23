<script setup lang="ts">
import { computed } from 'vue'
import type { History } from '../api/api'
import { cpuText, memText } from '../lib/format'
import HistoryBar from './HistoryBar.vue'
import PinButton from './PinButton.vue'
import type { Project } from './project'
import { isOn, sumOf, worstOf } from './project'
import { statusOf } from './service'

const props = defineProps<{ project: Project; history?: History }>()
const single = computed(() => props.project.services.length === 1)
const worst = computed(() => worstOf(props.project))
const status = computed(() => statusOf(worst.value))
const past = computed(() => props.history?.services[worst.value.id])
const use = computed(() => {
  const { containers } = props.project
  const cpu = cpuText(sumOf(containers, 'cpu'))
  return [cpu && `CPU ${cpu}`, memText(sumOf(containers, 'mem'))].filter(Boolean).join(', ')
})
</script>

<template>
  <article class="panel">
    <header>
      <h4>
        <RouterLink v-if="single" class="cover" :to="`/services/${worst.id}`">{{ project.name }}</RouterLink>
        <template v-else>{{ project.name }}</template>
      </h4>
      <span class="state" :data-tone="status.tone">{{ project.containers.length ? `${project.containers.filter(isOn).length} of ${project.containers.length} containers` : status.text }}</span>
      <PinButton v-if="single" :service="worst" />
    </header>
    <ul v-if="!single">
      <li v-for="service in project.services" :key="service.id">
        <RouterLink :to="`/services/${service.id}`"><span>{{ service.name }}</span></RouterLink>
        <PinButton :service="service" />
      </li>
    </ul>
    <footer>
      <HistoryBar :day="past?.day" :start="history?.start" />
      <p class="row spread muted small number"><span>{{ past ? `${past.uptime}% up in 24 h` : 'No history yet' }}</span><span>{{ use }}</span></p>
    </footer>
  </article>
</template>

<style scoped>
.panel { position: relative; gap: 10px; }
.panel:has(.cover:hover) { background: var(--hover); }
.panel:has(.cover:active) { background: var(--pressed-bg); }
header { display: flex; align-items: center; gap: 8px; min-height: 32px; margin-inline-end: -8px; }
h4 { flex: 1; min-width: 0; margin: 0; font-size: 15px; overflow-wrap: anywhere; }
header > .state { margin-inline-end: 8px; }
header > .state:has(+ .icon-button) { margin: 0; }
.cover { color: var(--text); text-decoration: none; }
/* The whole card opens the service; the pin stays above. */
.cover::after { content: ""; position: absolute; inset: 0; border-radius: var(--radius); }
.cover:focus-visible { outline: 0; }
.cover:focus-visible::after { outline: 2px solid var(--focus); outline-offset: -2px; }
.icon-button { position: relative; z-index: 1; }
ul { margin: 0 -8px; padding: 0; list-style: none; }
li { display: flex; align-items: center; }
li a { display: flex; align-items: center; flex: 1; min-width: 0; min-height: 36px; padding: 0 8px; color: var(--text); text-decoration: none; overflow-wrap: anywhere; }
li a:hover { background: var(--hover); }
li a:active { background: var(--pressed-bg); }
footer { display: grid; gap: 6px; }
@media (max-width: 767px) { li a { min-height: 44px; } }
</style>
