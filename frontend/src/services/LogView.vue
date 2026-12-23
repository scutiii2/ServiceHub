<script setup lang="ts">
import { computed, nextTick, ref, useId, watch } from 'vue'
import type { Service } from '../api/api'
import { useApi } from '../api/api'
import { ApiError } from '../api/http'
import { useData } from '../lib/data'
import { errorText } from '../lib/format'
import Icon from '../ui/Icon.vue'
import PasswordField from '../ui/PasswordField.vue'
import { linesOf, logPassword } from './logs'
import { isOn } from './project'

const props = defineProps<{ service: Service }>()
/** The container whose log shows. */
const name = defineModel<string>('name', { default: '' })

const api = useApi()
const id = useId()
const { data: config } = useData('config')
const typed = ref('')
const find = ref('')
const text = ref<string>()
const error = ref('')
const busy = ref(false)
const box = ref<HTMLElement>()

const chosen = computed(() => {
  const all = props.service.containers
  return (all.find((item) => item.name === name.value) ?? all.find((item) => !isOn(item)) ?? all[0])?.name
})
const lines = computed(() => linesOf(text.value ?? '').filter((line) => line.text.toLowerCase().includes(find.value.trim().toLowerCase())))

let round = 0
async function load(password = logPassword.value) {
  if (!chosen.value || !password) return
  const mine = ++round
  busy.value = true
  error.value = ''
  try {
    const answer = await api.getLogs(props.service.id, chosen.value, password)
    if (mine !== round) return
    text.value = answer
    logPassword.value = password
    typed.value = ''
    await nextTick()
    box.value?.scrollTo(0, box.value.scrollHeight)
  } catch (caught) {
    if (mine !== round) return
    if (caught instanceof ApiError && [401, 403].includes(caught.status)) logPassword.value = ''
    error.value = errorText(caught)
  } finally {
    if (mine === round) busy.value = false
  }
}
function unlock() {
  if (busy.value) return
  if (typed.value) void load(typed.value)
  else error.value = 'Enter the admin password.'
}
function lock() {
  round++
  busy.value = false
  logPassword.value = ''
  text.value = undefined
  error.value = ''
}
watch(chosen, () => { text.value = undefined; void load() }, { immediate: true })
</script>

<template>
  <p v-if="!service.containers.length" class="muted">The hub finds no container for this service, so it has no log to show.</p>
  <div v-else-if="config?.control_enabled === false" class="lock">
    <h3>Logs need the admin password</h3>
    <p class="muted">Set it first. Logs can show secrets.</p>
    <a class="primary" href="setup">Set password</a>
  </div>
  <form v-else-if="!logPassword" class="lock" novalidate @submit.prevent="unlock">
    <h3>Logs are locked</h3>
    <p class="muted">They can show secrets. The password is kept until you reload the page.</p>
    <PasswordField v-model="typed" secret="admin password" aria-label="Admin password" placeholder="Admin password" autocomplete="off" :aria-invalid="!!error" :aria-describedby="`${id}-error`" />
    <p :id="`${id}-error`" class="field-error" role="alert">{{ error }}</p>
    <button class="primary" type="submit" :aria-busy="busy" :disabled="busy"><span v-if="busy" class="spinner" /><span :class="{ gone: busy }">Unlock</span></button>
  </form>
  <div v-else class="logs">
    <div class="tools">
      <select :value="chosen" aria-label="Container" @change="name = ($event.target as HTMLSelectElement).value">
        <option v-for="item in service.containers" :key="item.name" :value="item.name">{{ item.name }}{{ isOn(item) ? '' : ' (off)' }}</option>
      </select>
      <input v-model="find" type="text" aria-label="Find in the log" placeholder="Find in the log">
      <button class="icon-button" type="button" aria-label="Load the log again" title="Load again" :disabled="busy" @click="load()"><span v-if="busy" class="spinner" /><Icon v-else name="refresh" /></button>
      <button class="icon-button" type="button" aria-label="Lock logs" title="Lock logs" @click="lock"><Icon name="lock" /></button>
    </div>
    <p v-if="error" class="error" role="alert">{{ error }}</p>
    <div v-if="text === undefined && busy" class="skeleton wait" role="status"><span class="sr-only">Loading the log…</span></div>
    <pre v-else-if="text !== undefined" ref="box" tabindex="0" aria-label="Log, last 300 lines"><span v-for="(line, i) in lines" :key="i" class="line" :data-tone="line.tone"><time>{{ line.time }}</time>{{ line.text }}</span><span v-if="!lines.length" class="muted">{{ find ? 'No line matches.' : 'This log is empty.' }}</span></pre>
  </div>
</template>

<style scoped>
.logs { flex: 1; display: flex; flex-direction: column; gap: 8px; min-width: 0; min-height: 0; }
.tools { display: flex; flex: none; align-items: center; gap: 8px; }
.tools select { flex: 1 1 180px; min-width: 0; min-height: 34px; }
.tools input { flex: 1 1 140px; min-width: 0; min-height: 34px; }
pre, .wait { flex: 1; min-height: 160px; }
pre { padding: 10px 12px; border: 1px solid var(--line); line-height: 1.7; white-space: pre-wrap; overflow-wrap: anywhere; }
.line { display: block; color: var(--tone, inherit); }
time { margin-inline-end: 14px; color: var(--muted); }
.lock { flex: 1; display: grid; gap: 10px; align-content: center; justify-items: center; justify-self: center; align-self: center; width: min(100%, 320px); text-align: center; }
.lock .primary { display: inline-grid; place-items: center; min-width: 96px; }
.lock .primary > * { grid-area: 1 / 1; }
.gone { visibility: hidden; }
</style>
