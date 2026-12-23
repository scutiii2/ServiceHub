import type { Api } from './api'
import { request } from './http'

/** Compose stops the containers one by one, each with up to 10 s of grace. */
const CONTROL_TIMEOUT_MS = 300_000

export const hubApi = (): Api => ({
  listServices: () => request('services'),
  saveService: (body, id) => id ? request(`services/${id}`, { method: 'PUT', body }) : request('services', { method: 'POST', body }),
  removeService: (id) => request(`services/${id}`, { method: 'DELETE' }),
  control: (id, action, password) =>
    request(`services/${id}/${action}`, { method: 'POST', headers: { 'X-Hub-Password': password }, timeoutMs: CONTROL_TIMEOUT_MS }),
  discover: () => request('discover'),
  getConfig: () => request('config'),
  getHistory: () => request('history'),
  getLogs: async (id, container, password) =>
    (await request<{ text: string }>(`services/${id}/logs?container=${encodeURIComponent(container)}`, { headers: { 'X-Hub-Password': password } })).text,
  getAlerts: () => request('alerts'),
  saveAlerts: (body, password) => request('alerts', { method: 'PUT', body, headers: { 'X-Hub-Password': password } }),
  setUp: (code, password) => request('setup', { method: 'POST', body: { code, password } }),
})
