<script setup lang="ts">
import { computed, ref } from 'vue'
import type { Found } from '../api/api'
import { useApi } from '../api/api'
import { change, refresh, useData } from '../lib/data'
import FoundTile from '../services/FoundTile.vue'
import RetryButton from '../ui/RetryButton.vue'
import { HOLD_MS, press } from '../ui/usePress'

const api = useApi()
const { data: found, error, restart } = useData('found')
const onlyHealthy = ref(true)
// A stopped container cannot answer, so it stays in the list.
const shown = computed(() => found.value?.filter(({ healthy, state, added }) => !onlyHealthy.value || healthy || state !== 'running' || added))

const scanButton = ref<HTMLButtonElement>()
const scan = () => press(scanButton.value!, async () => { if (!await restart()) throw new Error() }, { lazy: true, loading: 'Scanning', done: 'Scanned' })

async function add({ name, url, port }: Found) {
  await api.saveService({ name, url, admin_path: '/admin/', open_url: '', direct: false, new_tab: false })
  void refresh(api, 'services').catch(() => {})
  // The badge takes the button's place, so the button shows its result first.
  setTimeout(() => change(api, 'found', (all) => all.map((item) => item.port === port ? { ...item, added: true } : item)), HOLD_MS)
}
</script>

<template>
  <div class="page">
    <h2 class="sr-only">Discover</h2>
    <section class="panel head">
      <div>
        <h3>Discover on this host</h3>
        <p class="small muted">Docker containers that publish a port on this machine. Adding one changes nothing on the container.</p>
      </div>
      <div class="row wrap">
        <label class="only"><input v-model="onlyHealthy" type="checkbox" role="switch"> Only services that answer /health</label>
        <button ref="scanButton" class="primary" type="button" :data-widest="'Scanning...\nScanned\nFailed'" @click="scan">Rescan</button>
      </div>
    </section>

    <p v-if="error" class="error" role="alert">{{ error }} <RetryButton :retry="restart" /></p>
    <p v-else-if="shown && !shown.length" class="muted">{{ found?.length ? 'No container answers /health. Turn the filter off to see every published port.' : 'No container publishes a port.' }}</p>
    <div class="grid tiles">
      <FoundTile v-for="item in shown" :key="`${item.name}:${item.port}`" :found="item" :add="() => add(item)" />
      <template v-if="!found && !error">
        <div v-for="n in 6" :key="n" class="skeleton" />
        <p class="sr-only" role="status">Scanning…</p>
      </template>
    </div>
  </div>
</template>

<style scoped>
.panel.head { display: flex; }
.head .row { gap: 8px 16px; }
.only { display: flex; align-items: center; gap: 10px; min-height: 32px; cursor: pointer; }
.tiles { grid-auto-rows: minmax(100px, auto); }
</style>
