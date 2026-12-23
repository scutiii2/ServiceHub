import { ref, shallowRef } from 'vue'
import type { Service } from '../api/api'

/** The one Add / Edit dialog (App.vue), opened from the sidebar and the pages. */
export const editorOpen = ref(false)
export const editorService = shallowRef<Service>()

export function openEditor(service?: Service) {
  editorService.value = service
  editorOpen.value = true
}
