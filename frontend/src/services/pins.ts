import { ref } from 'vue'
import { APP } from '../app.config'

const KEY = `${APP.key}.pins`

function saved(): string[] {
  try {
    const value: unknown = JSON.parse(localStorage.getItem(KEY) ?? '[]')
    return Array.isArray(value) ? value.filter((id) => typeof id === 'string') : []
  } catch { return [] }
}

/** Services this browser puts first. */
export const pins = ref(new Set(saved()))

export function togglePin(id: string) {
  const next = new Set(pins.value)
  if (!next.delete(id)) next.add(id)
  pins.value = next
  localStorage.setItem(KEY, JSON.stringify([...next]))
}
