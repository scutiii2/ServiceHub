<script setup lang="ts">
import { computed, reactive, ref, useId, watch } from 'vue'
import { useApi } from '../api/api'
import { refresh, useData } from '../lib/data'
import { errorText } from '../lib/format'
import AppDialog from '../ui/AppDialog.vue'
import PasswordField from '../ui/PasswordField.vue'
import { toast } from '../ui/toast'
import { press } from '../ui/usePress'

const open = defineModel<boolean>('open', { required: true })
const api = useApi()
const id = useId()
const { data: saved } = useData('alerts')
const { data: config } = useData('config')
const locked = computed(() => config.value?.control_enabled === false)
const form = reactive({ link: '', minutes: '5', degraded: false, password: '' })
const error = ref('')
const busy = ref(false)
const submit = ref<HTMLButtonElement>()
const off = ref<HTMLButtonElement>()

watch([open, saved], ([now]) => {
  if (!now || busy.value) return
  Object.assign(form, { link: '', minutes: String(saved.value?.minutes ?? 5), degraded: saved.value?.degraded ?? false, password: '' })
  error.value = ''
})

async function save(button: HTMLButtonElement, turnOff = false) {
  if (busy.value) return
  const minutes = Number(form.minutes)
  const link = form.link.trim()
  error.value = !turnOff && !link && !saved.value?.on ? 'Enter the address that gets the message.'
    : link && !/^https?:\/\/./.test(link) ? 'Enter an address that starts with http:// or https://.'
    : !Number.isInteger(minutes) || minutes < 1 || minutes > 1440 ? 'Enter 1 to 1440 minutes.'
    : !form.password ? 'Enter the admin password.' : ''
  if (error.value) return
  busy.value = true
  const result = await press(button, async () => {
    try {
      await api.saveAlerts({ ...(turnOff ? { link: '' } : link && { link }), minutes, degraded: form.degraded }, form.password)
    } catch (caught) {
      error.value = errorText(caught)
      throw caught
    }
    await refresh(api, 'alerts').catch(() => {})
  }, { lazy: true, loading: turnOff ? 'Turning off' : 'Testing' })
  busy.value = false
  if (!result?.ok) return
  toast(turnOff ? 'Alerts are off.' : 'Alerts are on. A test message was sent.', 'positive')
  open.value = false
}
</script>

<template>
  <AppDialog v-model:open="open" :labelledby="`${id}-title`" :dismissible="!busy">
    <h2 :id="`${id}-title`">Alerts</h2>
    <template v-if="locked">
      <p>Set the admin password first. Alerts need it.</p>
      <div class="dialog-actions">
        <button class="secondary" type="button" @click="open = false">Cancel</button>
        <a class="primary" href="setup" autofocus>Set password</a>
      </div>
    </template>
    <form v-else novalidate @submit.prevent="save(submit!)">
      <div class="field">
        <label :for="`${id}-link`">Send to</label>
        <input :id="`${id}-link`" v-model="form.link" autofocus type="url" autocomplete="off" spellcheck="false" :placeholder="saved?.on ? 'Saved. Leave empty to keep it' : 'https://ntfy.sh/my-topic'" :aria-describedby="`${id}-hint`">
        <p :id="`${id}-hint`" class="hint">Gets a plain text message, as ntfy expects it.</p>
      </div>
      <div class="field">
        <label :for="`${id}-minutes`">Minutes down before a message</label>
        <input :id="`${id}-minutes`" v-model="form.minutes" inputmode="numeric" autocomplete="off">
      </div>
      <label class="switch">
        <span>Also when degraded<span class="hint">It answers, but a container is off.</span></span>
        <input v-model="form.degraded" type="checkbox" role="switch">
      </label>
      <div class="field">
        <label :for="`${id}-password`">Admin password</label>
        <PasswordField :id="`${id}-password`" v-model="form.password" secret="admin password" autocomplete="off" :aria-describedby="`${id}-error`" />
        <p :id="`${id}-error`" class="field-error" role="alert">{{ error }}</p>
      </div>
      <div class="dialog-actions">
        <button v-if="saved?.on" ref="off" class="error off" type="button" :disabled="busy" :data-widest="'Turning off...\nFailed'" @click="save(off!, true)">Turn off</button>
        <button class="secondary" type="button" data-close :disabled="busy" @click="open = false">Cancel</button>
        <button ref="submit" class="primary" type="submit" :data-widest="'Testing...\nFailed'">Save</button>
      </div>
    </form>
  </AppDialog>
</template>

<style scoped>
form { display: grid; gap: 14px; }
form .dialog-actions { margin-top: 0; }
.off { margin-inline-end: auto; }
</style>
