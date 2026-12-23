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
export interface Service extends ServiceFields {
  id: string
  /** Its /health answers. */
  up: boolean
  kind: Kind
  /** Docker state of its containers, or `partial`. */
  state: string | null
  members: string[]
  project: string | null
}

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
  setUp(code: string, password: string): Promise<void>
}

export const apiKey: InjectionKey<Api> = Symbol('api')
export const useApi = () => inject(apiKey)!
