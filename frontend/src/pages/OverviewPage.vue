<script setup lang="ts">
import { computed, ref, shallowRef } from 'vue'
import type { Action, Service } from '../api/api'
import { useData } from '../lib/data'
import AlertsDialog from '../services/AlertsDialog.vue'
import ControlDialog from '../services/ControlDialog.vue'
import { openEditor } from '../services/editor'
import EventList from '../services/EventList.vue'
import { goToOpen } from '../services/go-to'
import IssueRow from '../services/IssueRow.vue'
import { pins } from '../services/pins'
import type { Project } from '../services/project'
import { projectsOf, worstOf } from '../services/project'
import ProjectCard from '../services/ProjectCard.vue'
import { statusOf } from '../services/service'
import Icon from '../ui/Icon.vue'
import RetryButton from '../ui/RetryButton.vue'

const HISTORY_MS = 60_000
const EVENTS = 12

const { data: services, error, restart } = useData('services')
const { data: history, error: historyError, restart: restartHistory } = useData('history', HISTORY_MS)

const toneOf = (project: Project) => statusOf(worstOf(project)).tone
const pinned = (project: Project) => project.services.some(({ id }) => pins.value.has(id))
const projects = computed(() => projectsOf(services.value ?? []))
const failing = computed(() => projects.value.filter((project) => toneOf(project) === 'fail'))
const degraded = computed(() => projects.value.filter((project) => toneOf(project) === 'part'))
const issues = computed(() => [...failing.value, ...degraded.value])
const answering = computed(() => projects.value.filter((project) => toneOf(project) !== 'fail').sort((a, b) => Number(pinned(b)) - Number(pinned(a))))

const heading = computed(() => {
  if (!services.value) return 'Overview'
  const down = services.value.filter((service) => statusOf(service).tone === 'fail').length
  if (!services.value.length) return 'No services yet'
  return down ? `${down} of ${services.value.length} services ${down === 1 ? 'is' : 'are'} down` : 'All services answer'
})
const note = computed(() => {
  const count = degraded.value.length
  if (!services.value?.length) return ''
  return count ? `${count} ${count === 1 ? 'project has' : 'projects have'} a container that is off.` : failing.value.length ? '' : 'All their containers run.'
})

const asking = ref(false)
const action = ref<Action>('start')
const target = shallowRef<Service>()
function ask(service: Service, next: Action) {
  target.value = service
  action.value = next
  asking.value = true
}
const alerting = ref(false)
</script>

<template>
  <div class="page">
    <header class="top">
      <div class="title" role="status">
        <h2>{{ heading }}</h2>
        <p class="muted">{{ note }}</p>
      </div>
      <button class="go" type="button" aria-haspopup="dialog" @click="goToOpen = true"><Icon name="search" />Go to a service<kbd>Ctrl K</kbd></button>
      <button class="icon-button" type="button" aria-haspopup="dialog" aria-label="Add service" title="Add service" @click="openEditor()"><Icon name="plus" /></button>
      <button class="icon-button" type="button" aria-haspopup="dialog" aria-label="Alerts" title="Alerts" @click="alerting = true"><Icon name="bell" /></button>
    </header>

    <p v-if="error" class="error" role="alert">{{ error }} <RetryButton :retry="restart" /></p>
    <template v-if="!services && !error">
      <div class="skeleton first" />
      <div class="cards"><div v-for="n in 3" :key="n" class="skeleton card" /></div>
      <p class="sr-only" role="status">Loading services…</p>
    </template>

    <button v-if="services && !services.length" class="new-tile" type="button" aria-haspopup="dialog" @click="openEditor()">
      <span class="plus"><Icon name="plus" /></span>
      <strong>Add service</strong>
    </button>

    <section v-if="issues.length" aria-labelledby="issues">
      <h3 id="issues">Needs attention <span class="muted">{{ issues.length }}</span></h3>
      <ul class="issues">
        <IssueRow v-for="project in issues" :key="project.key" :project="project" @control="ask" />
      </ul>
    </section>

    <section v-if="answering.length" aria-labelledby="answering">
      <h3 id="answering">Answering <span class="muted">{{ answering.length }}</span></h3>
      <div class="cards">
        <ProjectCard v-for="project in answering" :key="project.key" :project="project" :history="history" />
      </div>
    </section>

    <section v-if="services?.length" aria-labelledby="events">
      <h3 id="events">What happened</h3>
      <p v-if="historyError" class="error" role="alert">{{ historyError }} <RetryButton :retry="restartHistory" /></p>
      <EventList v-if="history" :events="history.events.slice(0, EVENTS)" link />
      <div v-else-if="!historyError" class="skeleton events" />
    </section>

    <ControlDialog v-if="target" v-model:open="asking" :service="target" :action="action" />
    <AlertsDialog v-model:open="alerting" />
  </div>
</template>

<style scoped>
.top { display: flex; align-items: center; gap: 8px; min-height: 44px; }
.title { flex: 1; min-width: 0; }
.title h2 { font-size: 20px; }
.go { display: flex; align-items: center; gap: 10px; width: min(100%, 300px); min-height: 36px; border-color: var(--edge); background: var(--surface); color: var(--muted); }
kbd { margin-inline-start: auto; padding: 1px 6px; border: 1px solid var(--edge); border-radius: var(--radius); font: 11px ui-monospace, Consolas, monospace; }
section { display: grid; grid-template-columns: minmax(0, 1fr); gap: 10px; }
h3 .muted { font-weight: 400; }
.issues { margin: 0; padding: 0; border: 1px solid var(--line); border-radius: var(--radius); background: var(--surface); list-style: none; }
.issues > * + * { border-top: 1px solid var(--line); }
.cards { display: grid; grid-template-columns: repeat(auto-fit, minmax(min(100%, 340px), 1fr)); align-items: start; gap: 16px; }
.first { height: 240px; }
.card { height: 130px; }
.events { height: 180px; }
@media (max-width: 767px) {
  .top { flex-wrap: wrap; }
  .title { flex-basis: 100%; }
  .go { flex: 1; width: auto; min-height: 44px; }
  kbd { display: none; }
}
</style>
