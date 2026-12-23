<script setup lang="ts">
import GoToDialog from './services/GoToDialog.vue'
import ServiceDialog from './services/ServiceDialog.vue'
import AppShell from './shell/AppShell.vue'
import ToastHost from './ui/ToastHost.vue'
</script>

<template>
  <AppShell><RouterView /></AppShell>
  <ServiceDialog />
  <GoToDialog />
  <ToastHost />
</template>
