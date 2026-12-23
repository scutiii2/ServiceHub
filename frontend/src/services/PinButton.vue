<script setup lang="ts">
import type { Service } from '../api/api'
import Icon from '../ui/Icon.vue'
import { pins, togglePin } from './pins'

defineProps<{ service: Service }>()
</script>

<template>
  <button class="icon-button" :class="{ pinned: pins.has(service.id) }" type="button" :aria-label="`${pins.has(service.id) ? 'Unpin' : 'Pin'} ${service.name}`"
    :title="pins.has(service.id) ? 'Unpin' : 'Pin to the top'" @click.stop="togglePin(service.id)"><Icon name="pin" /></button>
</template>

<style scoped>
.pinned { color: var(--accent); }
.pinned .icon { fill: currentColor; }
</style>
