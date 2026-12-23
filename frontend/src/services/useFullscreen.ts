import { nextTick, onBeforeUnmount, onMounted, ref } from 'vue'
import type { Ref } from 'vue'

type Element = Ref<HTMLElement | undefined>

/** Native fullscreen, or the whole hub window when the page around the hub does not allow it. */
export function useFullscreen(stage: Element, enterButton: Element, exitButton: Element) {
  const full = ref(false)

  async function show(value: boolean) {
    if (full.value === value) return
    full.value = value
    await nextTick()
    const button = value ? exitButton : enterButton
    button.value?.focus()
  }
  async function enter() {
    // The window fills at once; native fullscreen follows when the browser grants it.
    void stage.value?.requestFullscreen?.().catch(() => {})
    await show(true)
  }
  async function exit() {
    if (document.fullscreenElement) await document.exitFullscreen()
    await show(false)
  }
  const onChange = () => { void show(!!document.fullscreenElement) }
  const onKey = ({ key }: KeyboardEvent) => { if (key === 'Escape' && full.value && !document.fullscreenElement) void show(false) }

  onMounted(() => {
    document.addEventListener('fullscreenchange', onChange)
    document.addEventListener('keydown', onKey)
  })
  onBeforeUnmount(() => {
    document.removeEventListener('fullscreenchange', onChange)
    document.removeEventListener('keydown', onKey)
  })
  return { full, enter, exit }
}
