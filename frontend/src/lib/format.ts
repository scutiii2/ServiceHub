export const errorText = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong.'

/** How long ago, or how long already: "40 min", "3 h", "2 days". Empty for an unknown time. */
export function ago(ms: number, now = Date.now()): string {
  // Docker writes the year 1 for "never".
  if (!(ms > 0)) return ''
  const minutes = Math.floor((now - ms) / 60_000)
  if (minutes < 1) return 'less than a minute'
  if (minutes < 60) return `${minutes} min`
  const hours = Math.floor(minutes / 60)
  return hours < 48 ? `${hours} h` : `${Math.floor(hours / 24)} days`
}

export const cpuText = (value: number | null) => value === null ? '' : `${value.toFixed(1)}%`
export function memText(bytes: number | null): string {
  if (bytes === null) return ''
  const mb = bytes / 1024 ** 2
  return mb >= 1000 ? `${(mb / 1024).toFixed(1)} GB` : `${Math.round(mb)} MB`
}
export const clock = (ms: number) => new Date(ms).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
