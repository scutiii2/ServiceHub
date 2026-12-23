<script setup lang="ts">
import { nextTick, onMounted, reactive, ref, useId } from 'vue'
import { useApi } from '../api/api'
import { ApiError } from '../api/http'
import { errorText } from '../lib/format'
import AuthFrame from '../ui/AuthFrame.vue'
import PasswordField from '../ui/PasswordField.vue'

const api = useApi()
const id = useId()
const form = reactive({ code: '', password: '' })
const errors = reactive({ code: '', password: '' })
const working = ref(false)
const codeField = ref<HTMLInputElement>()
const passwordField = ref<InstanceType<typeof PasswordField>>()
onMounted(() => codeField.value?.focus())

async function submit() {
  if (working.value) return
  errors.code = form.code.trim() ? '' : 'Enter the setup code.'
  errors.password = /^[!-~]{12,128}$/.test(form.password) ? '' : 'Use 12 to 128 letters, digits or symbols, without spaces.'
  if (errors.code || errors.password) return
  working.value = true
  try {
    await api.setUp(form.code.trim(), form.password)
    location.replace('./')
  } catch (caught) {
    // Only a 422 is about the password.
    const aboutPassword = caught instanceof ApiError && caught.status === 422
    errors[aboutPassword ? 'password' : 'code'] = errorText(caught)
    working.value = false
    await nextTick()
    const field = aboutPassword ? passwordField : codeField
    field.value?.focus()
  }
}
</script>

<template>
  <AuthFrame heading="Admin password" :working="working" step="Saving the password…">
    <form class="auth-form" novalidate @submit.prevent="submit">
      <p class="muted">The hub asks for it before it starts, stops or restarts a container.</p>
      <div class="auth-field">
        <label :for="`${id}-code`">Setup code</label>
        <input :id="`${id}-code`" ref="codeField" v-model="form.code" autocomplete="one-time-code" spellcheck="false" autocapitalize="off" placeholder="From the ServiceHub log"
          :aria-invalid="!!errors.code" :aria-describedby="`${id}-code-error`">
        <span :id="`${id}-code-error`" class="field-error" role="alert">{{ errors.code }}</span>
      </div>
      <div class="auth-field">
        <label :for="`${id}-new`">New password</label>
        <PasswordField :id="`${id}-new`" ref="passwordField" v-model="form.password" autocomplete="new-password" placeholder="12 characters or more"
          :aria-invalid="!!errors.password" :aria-describedby="`${id}-new-error`" />
        <span :id="`${id}-new-error`" class="field-error" role="alert">{{ errors.password }}</span>
      </div>
      <button class="primary" type="submit">Set password</button>
      <a class="secondary" href="./">Back to ServiceHub</a>
    </form>
  </AuthFrame>
</template>
