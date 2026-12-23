<script setup lang="ts">
import { computed } from 'vue'
import { useData } from '../lib/data'
import { openEditor } from '../services/editor'
import ServiceTile from '../services/ServiceTile.vue'
import Icon from '../ui/Icon.vue'
import RetryButton from '../ui/RetryButton.vue'

const { data: services, error, restart } = useData('services')
const answering = computed(() => services.value?.filter(({ up }) => up).length)
</script>

<template>
  <div class="page">
    <h2 class="sr-only">Overview</h2>
    <section class="panel head">
      <div>
        <h3>Services</h3>
        <p class="small muted">Open one to use its admin page here.</p>
      </div>
      <p class="number" role="status">
        <template v-if="services"><strong class="count">{{ answering }}</strong> <span class="muted">of {{ services.length }} answering</span></template>
        <span v-else-if="!error" class="skeleton-value wide" />
      </p>
    </section>

    <p v-if="error" class="error" role="alert">{{ error }} <RetryButton :retry="restart" /></p>
    <div class="grid tiles">
      <button class="new-tile" type="button" aria-haspopup="dialog" @click="openEditor()">
        <span class="plus"><Icon name="plus" /></span>
        <strong>Add service</strong>
      </button>
      <ServiceTile v-for="service in services" :key="service.id" :service="service" @edit="openEditor(service)" />
      <template v-if="!services && !error">
        <div v-for="n in 5" :key="n" class="skeleton" />
        <p class="sr-only" role="status">Loading services…</p>
      </template>
    </div>
  </div>
</template>

<style scoped>
.panel.head { display: flex; }
.count { font-size: 20px; }
.tiles { grid-auto-rows: minmax(100px, auto); }
.new-tile { padding: 8px; }
.new-tile .plus { margin-block-end: 2px; }
</style>
