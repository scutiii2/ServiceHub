<script setup lang="ts">
import { reactive, ref, useId, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useApi } from '../api/api'
import { HOME } from '../app.config'
import { change, refresh } from '../lib/data'
import { errorText } from '../lib/format'
import AppDialog from '../ui/AppDialog.vue'
import ConfirmDialog from '../ui/ConfirmDialog.vue'
import { press } from '../ui/usePress'
import { editorOpen as open, editorService as service } from './editor'

const ADMIN_PATH = '/admin/'

const api = useApi()
const router = useRouter()
const id = useId()
const form = reactive({ name: '', url: '', open_url: '', admin_path: '', direct: false, new_tab: false })
const errors = reactive({ name: '', url: '', server: '' })
const busy = ref(false)
const removing = ref(false)
const submit = ref<HTMLButtonElement>()

watch(open, (now) => {
  // Kept while it closes, so the fields do not empty in view.
  if (!now) return
  const { name = '', url = '', open_url = '', admin_path = '', direct = false, new_tab = false } = service.value ?? {}
  Object.assign(form, { name, url, open_url, admin_path: admin_path === ADMIN_PATH ? '' : admin_path, direct, new_tab })
  Object.assign(errors, { name: '', url: '', server: '' })
})

/** Tab or Right arrow in an empty field takes its grey suggestion, like a shell. */
function suggest(event: KeyboardEvent) {
  const field = event.target
  if (!(field instanceof HTMLInputElement) || field.dataset.suggest === undefined || field.value) return
  if (event.key !== 'ArrowRight' && (event.key !== 'Tab' || event.shiftKey)) return
  event.preventDefault()
  field.value = field.placeholder
  field.dispatchEvent(new Event('input', { bubbles: true }))
}

async function save() {
  if (busy.value) return
  errors.name = form.name.trim() ? '' : 'Enter a name.'
  errors.url = /^https?:\/\/./.test(form.url.trim()) ? '' : 'Enter an address that starts with http:// or https://.'
  errors.server = ''
  if (errors.name || errors.url) return
  busy.value = true
  await press(submit.value!, async () => {
    try {
      const saved = await api.saveService({ ...form, admin_path: form.admin_path.trim() || ADMIN_PATH }, service.value?.id)
      await refresh(api, 'services').catch(() => {}) // it is saved; the page shows its own load error
      open.value = false
      await router.push(`/services/${saved.id}`)
    } catch (caught) {
      errors.server = errorText(caught)
      throw caught
    }
  }, { lazy: true, loading: 'Saving', done: 'Saved' })
  busy.value = false
}

async function remove() {
  const known = service.value!.id
  await api.removeService(known)
  open.value = false
  if (router.currentRoute.value.params.id === known) await router.replace(HOME)
  await change(api, 'services', (all) => all.filter((item) => item.id !== known))
}
</script>

<template>
  <AppDialog v-model:open="open" data-size="medium" :labelledby="`${id}-title`" :dismissible="!busy">
    <form novalidate @submit.prevent="save" @keydown="suggest">
      <h2 :id="`${id}-title`">{{ service ? 'Edit service' : 'Add service' }}</h2>
      <div class="dialog-body">
        <div class="field">
          <label :for="`${id}-name`">Name</label>
          <input :id="`${id}-name`" v-model="form.name" autofocus autocomplete="off" placeholder="What the sidebar shows" :aria-invalid="!!errors.name" :aria-describedby="`${id}-name-error`">
          <p :id="`${id}-name-error`" class="field-error">{{ errors.name }}</p>
        </div>
        <div class="field">
          <label :for="`${id}-url`">Address</label>
          <input :id="`${id}-url`" v-model="form.url" data-suggest type="url" autocomplete="off" spellcheck="false" placeholder="http://host.docker.internal:29202" :aria-invalid="!!errors.url" :aria-describedby="`${id}-url-note`">
          <p :id="`${id}-url-note`" :class="errors.url ? 'field-error' : 'hint'">{{ errors.url || 'Use host.docker.internal or the LAN IP, not a container hostname.' }}</p>
        </div>
        <div class="field">
          <label :for="`${id}-open`">Link address (optional)</label>
          <input :id="`${id}-open`" v-model="form.open_url" data-suggest type="url" autocomplete="off" spellcheck="false" placeholder="http://scutiserver1.local:26501" :aria-describedby="`${id}-open-hint`">
          <p :id="`${id}-open-hint`" class="hint">What your browser opens when the hub's proxy is skipped. Leave it empty to use the address above.</p>
        </div>
        <div class="field">
          <label :for="`${id}-path`">Admin path</label>
          <input :id="`${id}-path`" v-model="form.admin_path" data-suggest autocomplete="off" spellcheck="false" :placeholder="ADMIN_PATH">
        </div>
        <div class="field-row">
          <label class="switch">
            <span>Open directly<span class="hint">Skip the hub's proxy.</span></span>
            <input v-model="form.direct" type="checkbox" role="switch">
          </label>
          <label class="switch">
            <span>Open in a new tab<span class="hint">For pages that refuse frames.</span></span>
            <input v-model="form.new_tab" type="checkbox" role="switch">
          </label>
        </div>
      </div>
      <p class="field-error" role="alert">{{ errors.server }}</p>
      <div class="dialog-actions">
        <button v-if="service" class="error remove" type="button" aria-haspopup="dialog" :disabled="busy" @click="removing = true">Remove</button>
        <button class="secondary" type="button" data-close :disabled="busy" @click="open = false">Cancel</button>
        <button ref="submit" class="primary" type="submit" :data-widest="'Saving...\nFailed'">Save</button>
      </div>
    </form>
  </AppDialog>
  <ConfirmDialog v-model:open="removing" title="Remove this service?" action="Remove" :work="remove">
    “{{ service?.name }}” leaves the hub. Its containers keep running.
  </ConfirmDialog>
</template>

<style scoped>
/* Room for the focus ring, which the scrolling box would cut. */
.dialog-body { margin: -4px; padding: 4px; }
.remove { margin-inline-end: auto; }
.dialog-actions { margin-top: 4px; }
</style>
