<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { useData } from '../lib/data'
import AppDialog from '../ui/AppDialog.vue'
import { goToOpen as open } from './go-to'
import PinButton from './PinButton.vue'
import { pins } from './pins'
import { hostOf, statusOf } from './service'

const router = useRouter()
const { data: services, error } = useData('services')
const text = ref('')
const at = ref(0)
const list = ref<HTMLElement>()

const hits = computed(() => (services.value ?? [])
  .filter(({ name, project, url }) => `${name} ${project ?? ''} ${hostOf(url)}`.toLowerCase().includes(text.value.trim().toLowerCase()))
  .sort((a, b) => Number(pins.value.has(b.id)) - Number(pins.value.has(a.id))))
const current = computed(() => hits.value[Math.min(at.value, hits.value.length - 1)])

watch(open, (now) => { if (now) { text.value = ''; at.value = 0 } })
watch(text, () => { at.value = 0 })

function go(id?: string) {
  if (!id) return
  open.value = false
  void router.push(`/services/${id}`)
}
function move(by: number) {
  if (!hits.value.length) return
  at.value = (at.value + by + hits.value.length) % hits.value.length
  void nextTick(() => list.value?.querySelector('[aria-selected=true]')?.scrollIntoView({ block: 'nearest' }))
}
function onKey(event: KeyboardEvent) {
  if (!(event.ctrlKey || event.metaKey) || event.key.toLowerCase() !== 'k') return
  event.preventDefault()
  if (!document.querySelector('dialog[open]')) open.value = true
}
onMounted(() => addEventListener('keydown', onKey))
onBeforeUnmount(() => removeEventListener('keydown', onKey))
</script>

<template>
  <AppDialog v-model:open="open" label="Go to a service" data-size="medium">
    <input v-model="text" autofocus type="text" role="combobox" aria-expanded="true" aria-controls="go-to-list" :aria-activedescendant="current && `go-to-${current.id}`"
      aria-label="Name, project or port" autocomplete="off" spellcheck="false" placeholder="Name, project or port"
      @keydown.down.prevent="move(1)" @keydown.up.prevent="move(-1)" @keydown.enter.prevent="go(current?.id)">
    <ul id="go-to-list" ref="list" class="dialog-body" role="listbox" aria-label="Services">
      <li v-for="(service, i) in hits" :id="`go-to-${service.id}`" :key="service.id" role="option" :aria-selected="service === current" @mousemove="at = i" @click="go(service.id)">
        <span class="name"><strong>{{ service.name }}</strong> <span class="muted small">{{ hostOf(service.url) }}</span></span>
        <span class="state" :data-tone="statusOf(service).tone">{{ statusOf(service).text }}</span>
        <PinButton :service="service" />
      </li>
    </ul>
    <p v-if="!hits.length" class="none muted" role="status">{{ error || (!services ? 'Loading services…' : services.length ? `No service matches “${text}”.` : 'No services yet.') }}</p>
  </AppDialog>
</template>

<style scoped>
input { flex: none; min-height: 40px; margin-block-end: 12px; font-size: 15px; }
.dialog-body { gap: 2px; margin-block: 0; padding: 0; list-style: none; }
li { display: flex; align-items: center; gap: 12px; min-width: 0; min-height: 44px; padding: 4px 6px 4px 12px; border-radius: var(--radius); cursor: pointer; }
li[aria-selected=true] { background: var(--hover); }
.name { flex: 1; min-width: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.none { position: absolute; inset: 76px 16px auto; text-align: center; }
</style>
