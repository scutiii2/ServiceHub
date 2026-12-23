<script setup lang="ts">
import { computed } from 'vue'
import type { Service } from '../api/api'
import Icon from '../ui/Icon.vue'
import { hasControl, hostOf, statusOf } from './service'

const props = defineProps<{ service: Service }>()
const emit = defineEmits<{ edit: [] }>()
const status = computed(() => statusOf(props.service))
</script>

<template>
  <article class="tile">
    <div class="tile-text">
      <RouterLink class="row-open" :to="`/services/${service.id}`" :title="service.name">{{ service.name }}</RouterLink>
      <p class="muted small host">{{ hostOf(service.url) }}</p>
      <p class="row foot">
        <span class="state" :data-tone="status.tone">{{ status.text }}</span>
        <span v-if="hasControl(service)" class="muted small">{{ service.kind === 'compose' ? `Compose, ${service.members.length} containers` : 'Container' }}</span>
      </p>
    </div>
    <button class="icon-button" type="button" aria-haspopup="dialog" :aria-label="`Edit ${service.name}`" title="Edit" @click="emit('edit')"><Icon name="edit" /></button>
  </article>
</template>

<style scoped>
.tile { align-items: flex-start; padding: 14px 8px 14px 16px; background: var(--surface); }
.tile:hover { background: var(--hover); }
.row-open { font-size: 15px; }
.host { overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.foot { gap: 16px; margin-top: 10px; }
</style>
