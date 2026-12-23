import { inject } from 'vue'
import type { InjectionKey } from 'vue'

export type Kind = 'container' | 'compose' | 'missing' | 'unknown' | null
export type Action = 'start' | 'stop' | 'restart'

export interface ServiceFields {
  name: string
  url: string
  admin_path: string
  /** The address the browser uses; empty means `url`. */
  open_url: string
  /** Skip the hub's proxy. */
  direct: boolean
  /** Never in the frame. */
  new_tab: boolean
}
export interface Container {
  name: string
  state: string
  exit_code: number | null
  /** Docker ended it because it used too much memory. */
  oom: boolean
  /** When it started, or when it ended. */
  since: string | null
  /** In percent of one core; null until it was measured twice. */
  cpu: number | null
  mem: number | null
}
export interface Service extends ServiceFields {
  id: string
  /** Its /health answers. */
  up: boolean
  kind: Kind
  /** Docker state of its containers, or `partial`. */
  state: string | null
  members: string[]
  project: string | null
  containers: Container[]
  /** Start of its state now, in seconds; null when the hub does not know it yet. */
  since: number | null
}

export type Tone = 'ok' | 'part' | 'fail'
export interface HubEvent { at: number; service: string; tone: Tone; text: string }
export interface History {
  /** Start of the first half hour, in seconds. */
  start: number
  /** 48 half hours, oldest first; null while the hub was off. */
  services: Record<string, { day: (Tone | null)[]; uptime: number }>
  /** Newest first. */
  events: HubEvent[]
}
export interface Alerts { on: boolean; minutes: number; degraded: boolean }
/** Without `link` the saved address stays; an empty one turns alerts off. */
export interface AlertsInput { link?: string; minutes: number; degraded: boolean }

export interface Found {
  name: string
  port: number
  url: string
  kind: Kind
  state: string
  members: string[]
  healthy: boolean
  added: boolean
}

export interface Config { control_enabled: boolean }

export interface Api {
  listServices(): Promise<Service[]>
  /** Without `id` it adds a service. */
  saveService(fields: ServiceFields, id?: string): Promise<{ id: string }>
  removeService(id: string): Promise<void>
  control(id: string, action: Action, password: string): Promise<void>
  discover(): Promise<Found[]>
  getConfig(): Promise<Config>
  getHistory(): Promise<History>
  getLogs(id: string, container: string, password: string): Promise<string>
  getAlerts(): Promise<Alerts>
  saveAlerts(alerts: AlertsInput, password: string): Promise<void>
  setUp(code: string, password: string): Promise<void>
}

export const apiKey: InjectionKey<Api> = Symbol('api')
export const useApi = () => inject(apiKey)!
