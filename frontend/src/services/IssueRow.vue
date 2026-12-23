<script setup lang="ts">
import { computed } from 'vue'
import type { Action, Service } from '../api/api'
import { ago } from '../lib/format'
import Icon from '../ui/Icon.vue'
import type { Project } from './project'
import { fixOf, reasonOf, worstOf } from './project'
import { statusOf } from './service'

const props = defineProps<{ project: Project }>()
const emit = defineEmits<{ control: [service: Service, action: Action] }>()
const worst = computed(() => worstOf(props.project))
const status = computed(() => statusOf(worst.value))
const time = computed(() => worst.value.since ? ago(worst.value.since * 1000) : '')
const fix = computed(() => fixOf(worst.value))
</script>

<template>
  <li>
    <div class="who">
      <RouterLink class="plain" :to="`/services/${worst.id}`">{{ project.name }}</RouterLink>
      <span class="state" :data-tone="status.tone">{{ status.text }}<template v-if="time"> for {{ time }}</template></span>
    </div>
    <div class="why">
      <p class="muted">{{ reasonOf(worst) }}</p>
      <p v-if="project.services.length > 1" class="all">
        <RouterLink v-for="service in project.services" :key="service.id" class="state" :data-tone="statusOf(service).tone" :to="`/services/${service.id}`">{{ service.name }}</RouterLink>
      </p>
    </div>
    <div class="row">
      <RouterLink v-if="worst.containers.length" class="icon-button" :to="`/services/${worst.id}?view=logs`" :aria-label="`Logs of ${project.name}`" title="Logs"><Icon name="logs" /></RouterLink>
      <button v-if="fix" class="secondary" type="button" aria-haspopup="dialog" :aria-label="`${fix === 'start' ? 'Start' : 'Restart'} ${project.name}`" @click="emit('control', worst, fix)">{{ fix === 'start' ? 'Start' : 'Restart' }}</button>
    </div>
  </li>
</template>

<style scoped>
li { display: grid; grid-template-columns: minmax(200px, 1fr) minmax(0, 2fr) 120px; align-items: center; gap: 4px 20px; min-height: 60px; padding: 10px 12px 10px 16px; }
.who { display: grid; gap: 1px; min-width: 0; }
.plain { color: var(--text); font-size: 14px; font-weight: 600; text-decoration: none; overflow-wrap: anywhere; }
.plain:hover, .all a:hover { text-decoration: underline; }
.why { min-width: 0; overflow-wrap: anywhere; }
.all { display: flex; flex-wrap: wrap; gap: 2px 14px; margin-top: 4px; }
.all a { text-decoration: none; }
.row { justify-content: flex-end; }
.secondary { min-width: 76px; }
@media (max-width: 767px) {
  li { grid-template-columns: minmax(0, 1fr) auto; }
  .why { grid-row: 2; grid-column: 1 / -1; }
  .all a { min-height: 32px; }
}
</style>
