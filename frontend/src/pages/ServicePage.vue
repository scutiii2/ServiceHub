<script setup lang="ts">
import { computed, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { HOME } from '../app.config'
import { useData } from '../lib/data'
import { dropLastService, keepLastService, lastService } from '../services/last-service'
import ServiceView from '../services/ServiceView.vue'
import RetryButton from '../ui/RetryButton.vue'

const route = useRoute()
const router = useRouter()
const { data: services, error, restart } = useData('services')
const id = computed(() => String(route.params.id ?? ''))
const service = computed(() => services.value?.find((item) => item.id === id.value))

watch([id, services], () => {
  if (!services.value || !id.value) return
  if (service.value) return keepLastService(id.value)
  // Removed, here or in another tab.
  if (lastService() === id.value) dropLastService()
  void router.replace(HOME)
}, { immediate: true })
</script>

<template>
  <ServiceView v-if="service" :key="service.id" :service="service" />
  <div v-else class="page">
    <p v-if="error" class="error" role="alert">{{ error }} <RetryButton :retry="restart" /></p>
    <div v-else class="skeleton opening" role="status"><span class="sr-only">Loading the service…</span></div>
  </div>
</template>

<style scoped>
.opening { min-height: 60vh; }
</style>
