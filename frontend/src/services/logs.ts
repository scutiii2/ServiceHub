import { ref } from 'vue'
import type { Tone } from '../api/api'

/** Kept in memory only: a reload locks the logs again. */
export const logPassword = ref('')

export interface LogLine { time: string; text: string; tone?: Tone }

const COLOURS = /\x1b\[[0-9;?]*[A-Za-z]/g
const STAMP = /^(\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d)\S*Z ?/

/** Docker puts a UTC time before each line. */
export function linesOf(log: string): LogLine[] {
  return log.split('\n').filter(Boolean).map((raw) => {
    const stamp = STAMP.exec(raw)
    const text = (stamp ? raw.slice(stamp[0].length) : raw).replace(COLOURS, '').trimEnd()
    const tone = /\b(error|fatal|critical|traceback|exception|panic)\b/i.test(text) ? 'fail' : /\bwarn(ing)?\b/i.test(text) ? 'part' : undefined
    return { time: stamp ? new Date(`${stamp[1]}Z`).toLocaleTimeString([], { hour12: false }) : '', text, tone }
  })
}
