<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { APP, HOME, NAV } from '../app.config'
import { useData } from '../lib/data'
import { openEditor } from '../services/editor'
import { statusOf } from '../services/service'
import Icon from '../ui/Icon.vue'
import { dark, swapTheme, themeLabel } from '../ui/theme'
import ThemeButton from '../ui/ThemeButton.vue'

const POLL_MS = 15_000

const route = useRoute()
const { data: services, error } = useData('services', POLL_MS)
const collapsed = ref(localStorage.getItem(`${APP.key}.sidebar`) === 'collapsed')
const tip = ref<{ text: string; top: number } | null>(null)

const serviceIndex = computed(() => services.value?.findIndex(({ id }) => id === route.params.id) ?? -1)
/** The row of the open page. The "Services" line between the pages and the services is a row too. */
const activeRow = computed(() => serviceIndex.value >= 0 ? NAV.length + 1 + serviceIndex.value : NAV.findIndex(({ to }) => to === route.path))
const crumbs = computed(() => [String(route.meta.title ?? ''), services.value?.[serviceIndex.value]?.name].filter(Boolean))

function toggle() {
  collapsed.value = !collapsed.value
  localStorage.setItem(`${APP.key}.sidebar`, collapsed.value ? 'collapsed' : 'expanded')
  tip.value = null
}

function showTip(event: Event, text: string) {
  if (!collapsed.value) return
  const box = (event.currentTarget as HTMLElement).getBoundingClientRect()
  tip.value = { text, top: box.top + box.height / 2 }
}
function hideTip() { tip.value = null }
function swap() {
  swapTheme()
  if (tip.value) tip.value.text = themeLabel.value
}
watch(() => route.path, hideTip)
</script>

<template>
  <div class="shell" :class="{ collapsed }">
    <header class="shell-head">
      <button class="shell-toggle" type="button" :aria-label="collapsed ? 'Expand sidebar' : 'Collapse sidebar'" :aria-expanded="!collapsed" @click="toggle">
        <Icon name="sidebar" />
      </button>
      <RouterLink :to="HOME" class="shell-title">{{ APP.name }}</RouterLink>
      <ol class="crumbs shell-crumbs" aria-label="Breadcrumb">
        <li v-for="crumb in crumbs" :key="crumb">{{ crumb }}</li>
      </ol>
    </header>

    <div class="shell-body">
      <nav class="shell-rail" aria-label="Main">
        <div class="shell-list" :class="{ selected: activeRow >= 0 }" :style="{ '--at': Math.max(activeRow, 0) }" @scroll.passive="hideTip">
          <RouterLink v-for="item in NAV" :key="item.to" :to="item.to" class="shell-nav" :aria-current="route.path === item.to ? 'page' : undefined"
            @mouseenter="showTip($event, item.label)" @mouseleave="hideTip" @focus="showTip($event, item.label)" @blur="hideTip">
            <Icon :name="item.icon" />
            <span>{{ item.label }}</span>
          </RouterLink>
          <div class="shell-group">
            <span>Services</span>
            <button class="icon-button" type="button" aria-haspopup="dialog" aria-label="Add service" title="Add service" @click="openEditor()"><Icon name="plus" /></button>
          </div>
          <RouterLink v-for="service in services" :key="service.id" :to="`/services/${service.id}`" class="shell-nav" :aria-current="route.params.id === service.id ? 'page' : undefined"
            @mouseenter="showTip($event, `${service.name} · ${statusOf(service).text}`)" @mouseleave="hideTip" @focus="showTip($event, `${service.name} · ${statusOf(service).text}`)" @blur="hideTip">
            <i class="shell-mark" :data-tone="statusOf(service).tone" aria-hidden="true">{{ service.name[0] }}</i>
            <span class="shell-name">{{ service.name }}</span>
            <b class="sr-only">{{ statusOf(service).text }}</b>
          </RouterLink>
          <template v-if="!services && !error">
            <div v-for="n in 5" :key="n" class="skeleton shell-wait" />
          </template>
        </div>
        <button class="shell-nav" type="button" @click="swap"
          @mouseenter="showTip($event, themeLabel)" @mouseleave="hideTip" @focus="showTip($event, themeLabel)" @blur="hideTip">
          <Icon :name="dark ? 'sun' : 'moon'" />
          <span>{{ themeLabel }}</span>
        </button>
      </nav>

      <main class="shell-main">
        <header class="shell-mhead">
          <RouterLink :to="HOME" class="shell-title">{{ APP.name }}</RouterLink>
          <ThemeButton />
        </header>
        <div class="shell-view" :class="{ still: route.params.id }">
          <slot />
        </div>
      </main>
    </div>

    <nav class="shell-tabs" aria-label="Main">
      <RouterLink v-for="item in NAV" :key="item.to" :to="item.to" class="shell-tab" :aria-current="route.path === item.to ? 'page' : undefined">
        <Icon :name="item.icon" />
        <span>{{ item.label }}</span>
      </RouterLink>
    </nav>

    <div v-if="tip" class="shell-tip" role="tooltip" :style="{ top: tip.top + 'px', left: '66px' }">{{ tip.text }}</div>
  </div>
</template>
