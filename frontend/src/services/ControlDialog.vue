<script setup lang="ts">
import { computed, ref, useId, watch } from 'vue'
import type { Action, Service } from '../api/api'
import { useApi } from '../api/api'
import { refresh, useData } from '../lib/data'
import { errorText } from '../lib/format'
import AppDialog from '../ui/AppDialog.vue'
import PasswordField from '../ui/PasswordField.vue'
import { toast } from '../ui/toast'
import { press } from '../ui/usePress'
import { targetOf } from './service'

const props = defineProps<{ service: Service; action: Action }>()
const open = defineModel<boolean>('open', { required: true })
const emit = defineEmits<{ done: [] }>()

const WORDS = {
  start: { label: 'Start', loading: 'Starting', done: 'started' },
  stop: { label: 'Stop', loading: 'Stopping', done: 'stopped' },
  restart: { label: 'Restart', loading: 'Restarting', done: 'restarted' },
}
const words = computed(() => WORDS[props.action])

const api = useApi()
const id = useId()
const { data: config } = useData('config')
const locked = computed(() => config.value?.control_enabled === false)
// Asked for every action and never stored in the browser.
const password = ref('')
const error = ref('')
const busy = ref(false)
const { data: services } = useData('services')
/** Other services of the same compose project: the action reaches them too. */
const others = computed(() => props.service.project ? (services.value ?? []).filter(({ id: other, project }) => other !== props.service.id && project === props.service.project).map(({ name }) => name) : [])
const submit = ref<HTMLButtonElement>()
const field = ref<InstanceType<typeof PasswordField>>()
watch(open, () => { password.value = error.value = '' })

async function run() {
  if (busy.value) return
  error.value = password.value ? '' : 'Enter the admin password.'
  if (error.value) return
  busy.value = true
  const result = await press(submit.value!, async () => {
    try {
      await api.control(props.service.id, props.action, password.value)
    } catch (caught) {
      error.value = errorText(caught)
      throw caught
    }
    await refresh(api, 'services').catch(() => {})
    void refresh(api, 'history').catch(() => {})
  }, { lazy: true, loading: words.value.loading })
  busy.value = false
  if (!result?.ok) return field.value?.focus()
  toast(`${props.service.name} ${words.value.done}.`, 'positive')
  open.value = false
  emit('done')
}
</script>

<template>
  <AppDialog v-model:open="open" :labelledby="`${id}-title`" :dismissible="!busy">
    <h2 :id="`${id}-title`">{{ words.label }} {{ service.name }}?</h2>
    <template v-if="locked">
      <p>Set the admin password first. Until then the hub cannot start or stop containers.</p>
      <div class="dialog-actions">
        <button class="secondary" type="button" @click="open = false">Cancel</button>
        <a class="primary" href="setup" autofocus>Set password</a>
      </div>
    </template>
    <form v-else novalidate @submit.prevent="run">
      <p>This applies to {{ targetOf(service) }}<template v-if="service.members.length > 1"> with {{ service.members.length }} containers</template>.<template v-if="others.length"> It also reaches <strong>{{ others.join(', ') }}</strong>.</template></p>
      <div class="field">
        <label :for="`${id}-password`">Admin password</label>
        <PasswordField :id="`${id}-password`" ref="field" v-model="password" autofocus autocomplete="off" placeholder="Asked for every action" :aria-invalid="!!error" :aria-describedby="`${id}-error`" />
        <p :id="`${id}-error`" class="field-error" role="alert">{{ error }}</p>
      </div>
      <div class="dialog-actions">
        <button class="secondary" type="button" data-close :disabled="busy" @click="open = false">Cancel</button>
        <button ref="submit" :class="action === 'start' ? 'primary' : 'error'" type="submit" :data-widest="`${words.loading}...\nFailed`">{{ words.label }}</button>
      </div>
    </form>
  </AppDialog>
</template>

<style scoped>
.field { margin-top: 16px; }
.dialog-actions { margin-top: 8px; }
</style>
