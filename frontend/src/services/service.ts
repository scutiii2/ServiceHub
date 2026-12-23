import type { Action, Service } from '../api/api'

export type Tone = 'ok' | 'fail' | 'part'

/** The hub can start and stop it. */
export const hasControl = ({ kind }: Pick<Service, 'kind'>) => kind === 'container' || kind === 'compose'

const isDown = ({ state }: Service) => state === 'exited' || state === 'missing'

export function statusOf(service: Service): { tone: Tone; text: string } {
  if (!hasControl(service)) return service.up ? { tone: 'ok', text: 'Online' } : { tone: 'fail', text: 'Offline' }
  if (isDown(service)) return { tone: 'fail', text: 'Stopped' }
  if (!service.up) return { tone: 'fail', text: 'Not answering' }
  return service.state === 'running' ? { tone: 'ok', text: 'Running' } : { tone: 'part', text: 'Degraded' }
}

export function actionsOf(service: Service): Action[] {
  if (!hasControl(service)) return []
  if (isDown(service)) return ['start']
  return service.state === 'running' ? ['stop', 'restart'] : ['start', 'stop', 'restart']
}

/** What the browser opens: through the hub's proxy, or the service's own address. */
export const pageUrl = ({ id, url, open_url, admin_path, direct, new_tab }: Service) =>
  (direct || new_tab ? open_url || url : `s/${id}`) + admin_path

export const hostOf = (url: string) => url.replace(/^https?:\/\//, '')

export const targetOf = ({ kind, project, members, name }: Service) =>
  kind === 'compose' ? `compose project “${project}”` : `container “${members[0] ?? name}”`
