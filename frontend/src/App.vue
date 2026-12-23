<script setup lang="ts">
import ServiceDialog from './services/ServiceDialog.vue'
import AppShell from './shell/AppShell.vue'
import ToastHost from './ui/ToastHost.vue'
</script>

<template>
  <AppShell><RouterView /></AppShell>
  <ServiceDialog />
  <ToastHost />
</template>
