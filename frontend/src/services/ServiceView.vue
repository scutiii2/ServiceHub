<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import type { Action, Service } from '../api/api'
import { HOME } from '../app.config'
import AlertBox from '../ui/AlertBox.vue'
import Icon from '../ui/Icon.vue'
import ControlDialog from './ControlDialog.vue'
import { openEditor } from './editor'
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
const warned = ref(true)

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
      <p class="muted small host">{{ hostOf(service.url) }}</p>
      <div class="actions">
        <button v-for="name in actionsOf(service)" :key="name" class="icon-button" :class="{ error: name === 'stop' }" type="button" aria-haspopup="dialog"
          :aria-label="`${ACTIONS[name].label} ${service.name}`" :title="ACTIONS[name].label" @click="ask(name)"><Icon :name="ACTIONS[name].icon" /></button>
        <span v-if="hasControl(service)" class="gap" aria-hidden="true" />
        <button class="icon-button" type="button" aria-haspopup="dialog" :aria-label="`Edit ${service.name}`" title="Edit" @click="openEditor(service)"><Icon name="edit" /></button>
        <button v-if="!service.new_tab && !asleep" ref="enterButton" class="icon-button" type="button" aria-label="Fullscreen" title="Fullscreen" @click="enter"><Icon name="expand" /></button>
        <a class="icon-button" :href="src" target="_blank" rel="noopener" aria-label="Open in a new tab" title="Open in a new tab"><Icon name="external" /></a>
      </div>
    </header>

    <div v-if="warned && hasControl(service)" class="warning">
      <AlertBox tone="warning" closable @close="warned = false">
        <template v-if="service.kind === 'compose'">Start, Stop and Restart apply to every container of compose project “{{ service.project }}”, helpers such as Ollama or a load balancer included.</template>
        <template v-else>Start, Stop and Restart act on this one container. Stopping it makes {{ service.name }} unavailable until it starts again.</template>
        <p class="members"><code v-for="member in service.members" :key="member">{{ member }}</code></p>
      </AlertBox>
    </div>

    <div v-if="service.new_tab" class="split-empty">
      <Icon name="external" />
      <h3>Opens in its own tab</h3>
      <p>This page cannot be shown inside the hub.</p>
      <a class="primary" :href="src" target="_blank" rel="noopener">Open in a new tab</a>
    </div>
    <div v-else-if="asleep" class="split-empty">
      <Icon name="plug" />
      <h3>{{ service.name }} does not answer</h3>
      <p>The page opens by itself when the service is back.</p>
      <div class="row">
        <button class="secondary" type="button" @click="asleep = false">Open anyway</button>
        <button v-if="actionsOf(service).includes('start')" class="primary" type="button" aria-haspopup="dialog" @click="ask('start')">Start</button>
      </div>
    </div>
    <div v-else ref="stage" class="stage" :class="{ full }">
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
.warning { flex: none; padding: 8px; border-block-end: 1px solid var(--line); }
.members { display: flex; flex-wrap: wrap; gap: 6px; margin-top: 6px; }
.split-empty h3 { color: var(--text); }
.split-empty .row { justify-content: center; margin-top: 6px; }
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
}
</style>
