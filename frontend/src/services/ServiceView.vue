<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import type { Action, Service } from '../api/api'
import { HOME } from '../app.config'
import { useData } from '../lib/data'
import Icon from '../ui/Icon.vue'
import ContainerTable from './ContainerTable.vue'
import ControlDialog from './ControlDialog.vue'
import { openEditor } from './editor'
import EventList from './EventList.vue'
import HistoryBar from './HistoryBar.vue'
import LogView from './LogView.vue'
import { fixOf, reasonOf } from './project'
import { actionsOf, hasControl, hostOf, pageUrl, statusOf } from './service'
import { useFullscreen } from './useFullscreen'

const props = defineProps<{ service: Service }>()

const ACTIONS: Record<Action, { label: string; icon: string }> = {
  start: { label: 'Start', icon: 'play' },
  stop: { label: 'Stop', icon: 'stop' },
  restart: { label: 'Restart', icon: 'refresh' },
}

const status = computed(() => statusOf(props.service))
const src = computed(() => pageUrl(props.service))

const VIEWS = [{ id: 'page', label: 'Page' }, { id: 'containers', label: 'Containers' }, { id: 'logs', label: 'Logs' }, { id: 'history', label: 'History' }]
const HISTORY_MS = 60_000
const route = useRoute()
const router = useRouter()
/** In the address, so a link can open the log. */
const view = computed(() => VIEWS.find(({ id }) => id === route.query.view)?.id ?? 'page')
const linkTo = (id: string) => ({ path: `/services/${props.service.id}`, query: id === 'page' ? {} : { view: id } })
const container = ref('')
function openLog(name = '') {
  container.value = name
  void router.replace(linkTo('logs'))
}
const { data: services } = useData('services')
const siblings = computed(() => props.service.project ? (services.value ?? []).filter(({ id, project }) => id !== props.service.id && project === props.service.project) : [])
const { data: history, error: historyError } = useData('history', HISTORY_MS)
const past = computed(() => history.value?.services[props.service.id])
const events = computed(() => (history.value?.events ?? []).filter(({ service }) => service === props.service.id))
const fix = computed(() => fixOf(props.service))

/** Hides the page of a service that is down when it opens or that was stopped here. One that goes down by itself keeps it, with what was typed there. */
const asleep = ref(!props.service.up)
watch(() => props.service.up, (up) => { if (up) asleep.value = false })

const loaded = ref(false)
/** Goes up to load the page again. */
const round = ref(0)
watch([src, round], () => { loaded.value = false })

const action = ref<Action>('start')
const asking = ref(false)
function ask(next: Action) {
  action.value = next
  asking.value = true
}
function onDone() {
  // Right after a start it may not answer yet.
  asleep.value = action.value === 'stop' || !props.service.up
  round.value++
}

const stage = ref<HTMLElement>()
const enterButton = ref<HTMLButtonElement>()
const exitButton = ref<HTMLButtonElement>()
const { full, enter, exit } = useFullscreen(stage, enterButton, exitButton)
</script>

<template>
  <div class="service">
    <header class="bar">
      <RouterLink class="icon-button back" :to="HOME" aria-label="All services" title="All services"><Icon name="chevron" /></RouterLink>
      <h2>{{ service.name }}</h2>
      <p class="state" :data-tone="status.tone" role="status">{{ status.text }}</p>
      <nav class="segmented" aria-label="Views of this service">
        <RouterLink v-for="item in VIEWS" :key="item.id" :to="linkTo(item.id)" replace :aria-current="view === item.id ? 'page' : undefined">{{ item.label }}</RouterLink>
      </nav>
      <p class="muted small host">{{ hostOf(service.url) }}</p>
      <div class="actions">
        <button v-for="name in actionsOf(service)" :key="name" class="icon-button" :class="{ error: name === 'stop' }" type="button" aria-haspopup="dialog"
          :aria-label="`${ACTIONS[name].label} ${service.name}`" :title="ACTIONS[name].label" @click="ask(name)"><Icon :name="ACTIONS[name].icon" /></button>
        <span v-if="hasControl(service)" class="gap" aria-hidden="true" />
        <button class="icon-button" type="button" aria-haspopup="dialog" :aria-label="`Edit ${service.name}`" title="Edit" @click="openEditor(service)"><Icon name="edit" /></button>
        <button v-if="!service.new_tab && !asleep && view === 'page'" ref="enterButton" class="icon-button" type="button" aria-label="Fullscreen" title="Fullscreen" @click="enter"><Icon name="expand" /></button>
        <a class="icon-button" :href="src" target="_blank" rel="noopener" aria-label="Open in a new tab" title="Open in a new tab"><Icon name="external" /></a>
      </div>
    </header>

    <section v-if="view !== 'page'" class="view" :class="{ still: view === 'logs' }">
      <template v-if="view === 'containers'">
        <p v-if="siblings.length" class="muted">Compose project “{{ service.project }}” also holds {{ siblings.map(({ name }) => name).join(', ') }}. Start, Stop and Restart reach all of them.</p>
        <ContainerTable v-if="service.containers.length" :containers="service.containers" @logs="openLog" />
        <p v-else class="muted">The hub finds no container that publishes the port of this service.</p>
      </template>
      <LogView v-else-if="view === 'logs'" v-model:name="container" :service="service" />
      <template v-else>
        <p v-if="historyError" class="error" role="alert">{{ historyError }}</p>
        <div v-if="!history && !historyError" class="skeleton wait" role="status"><span class="sr-only">Loading the history…</span></div>
        <template v-if="history">
          <p><template v-if="past"><strong>{{ past.uptime }}%</strong> <span class="muted">up in the last 24 hours</span></template><span v-else class="muted">Nothing recorded yet. The hub checks every 30 seconds.</span></p>
          <HistoryBar :day="past?.day" :start="history.start" tall />
          <EventList :events="events" />
        </template>
      </template>
    </section>

    <div v-if="service.new_tab" v-show="view === 'page'" class="split-empty">
      <Icon name="external" />
      <h3>Opens in its own tab</h3>
      <p>This page cannot be shown inside the hub.</p>
      <a class="primary" :href="src" target="_blank" rel="noopener">Open in a new tab</a>
    </div>
    <div v-else-if="asleep" v-show="view === 'page'" class="split-empty">
      <Icon name="plug" />
      <h3>{{ service.name }} does not answer</h3>
      <p v-if="!service.up" class="reason">{{ reasonOf(service) }}</p>
      <p>The page opens by itself when the service is back.</p>
      <div class="row">
        <button class="secondary" type="button" @click="asleep = false">Open anyway</button>
        <button v-if="service.containers.length" class="secondary" type="button" @click="openLog()">Open the log</button>
        <button v-if="fix" class="primary" type="button" aria-haspopup="dialog" @click="ask(fix)">{{ ACTIONS[fix].label }}</button>
      </div>
    </div>
    <div v-else v-show="view === 'page'" ref="stage" class="stage" :class="{ full }">
      <div v-if="full" class="stage-bar">
        <strong>{{ service.name }}</strong>
        <button ref="exitButton" class="icon-button" type="button" aria-label="Exit fullscreen" title="Exit fullscreen" @click="exit"><Icon name="collapse" /></button>
      </div>
      <iframe :key="round" :src="src" :title="`${service.name} admin page`" allow="clipboard-write" @load="loaded = true" />
      <div v-if="!loaded" class="loading" role="status"><span class="spinner" /><span class="muted">Opening {{ service.name }}…</span></div>
    </div>

    <ControlDialog v-model:open="asking" :service="service" :action="action" @done="onDone" />
  </div>
</template>

<style scoped>
.service { flex: 1; display: flex; flex-direction: column; min-height: 0; min-width: 0; }
.bar { display: flex; align-items: center; gap: 4px 12px; flex: none; min-height: 48px; padding: 4px 8px 4px 16px; border-block-end: 1px solid var(--line); }
.bar h2 { margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.host { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.state { flex: none; }
.actions { display: flex; align-items: center; gap: 2px; flex: none; }
.gap { width: 1px; height: 20px; margin-inline: 6px; background: var(--line); }
.icon-button.back { display: none; }
.back .icon { rotate: 180deg; }
.bar .segmented { flex: 0 1 400px; }
.view { flex: 1; display: flex; flex-direction: column; gap: 14px; min-height: 0; padding: 16px; padding-inline-end: calc(16px - var(--sb)); overflow-y: auto; scrollbar-gutter: stable; }
/* The log scrolls in its own box. */
.view.still { padding-inline-end: 16px; overflow: hidden; scrollbar-gutter: auto; }
.view > * { flex: none; }
.view.still > * { flex: 1; }
.wait { height: 200px; }
.reason { overflow-wrap: anywhere; }
.split-empty h3 { color: var(--text); }
.split-empty .row { flex-wrap: wrap; justify-content: center; margin-top: 6px; }
.stage { position: relative; flex: 1; display: flex; flex-direction: column; min-height: 0; background: var(--panel); }
.stage.full { position: fixed; inset: 0; z-index: 10; }
.stage-bar { display: flex; align-items: center; justify-content: space-between; flex: none; min-height: 40px; padding: 4px 8px 4px 16px; border-block-end: 1px solid var(--line); }
iframe { flex: 1; width: 100%; min-height: 0; border: 0; }
.loading { position: absolute; inset: 0; display: flex; align-items: center; justify-content: center; gap: 10px; background: var(--panel); }
@media (max-width: 767px) {
  .bar { flex-wrap: wrap; padding: 0 8px 4px; }
  .icon-button.back { display: inline-grid; }
  .bar h2 { flex: 1; min-width: 0; margin-inline-start: -8px; }
  .state { margin-inline-end: 8px; }
  .host { display: none; }
  .bar .segmented { order: 1; flex: 1 0 calc(100% - 16px); margin-inline: 8px; }
}
</style>
