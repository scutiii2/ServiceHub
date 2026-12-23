import type { Action, Container, Service, Tone } from '../api/api'
import { actionsOf, statusOf } from './service'

/** Services that start and stop together: one compose project, or a single service. */
export interface Project { key: string; name: string; services: Service[]; containers: Container[] }

const RANK: Record<Tone, number> = { fail: 0, part: 1, ok: 2 }

export function projectsOf(services: Service[]): Project[] {
  const all = new Map<string, Service[]>()
  for (const service of services) {
    const key = service.kind === 'compose' && service.project ? `project:${service.project}` : service.id
    all.set(key, [...all.get(key) ?? [], service])
  }
  return [...all].map(([key, members]) => ({
    key, services: members, containers: members[0].containers,
    name: members.length > 1 ? members[0].project! : members[0].name,
  }))
}

/** The service in the worst state: it speaks for the project. */
export const worstOf = ({ services }: Project) =>
  services.reduce((worst, service) => RANK[statusOf(service).tone] < RANK[statusOf(worst).tone] ? service : worst)

export const isOn = ({ state }: Container) => state === 'running'

export function containerNote({ state, exit_code, oom }: Container): string {
  if (state === 'running') return ''
  if (state === 'created') return 'Never started'
  if (state !== 'exited' && state !== 'dead') return state[0].toUpperCase() + state.slice(1)
  if (oom) return 'Ran out of memory'
  if (exit_code === 0 || exit_code === 143) return 'Stopped'
  return exit_code === 137 ? 'Killed' : `Failed with exit code ${exit_code}`
}

/** Why a service is not well, in one line. */
export function reasonOf(service: Service): string {
  const off = service.containers.filter((container) => !isOn(container))
  if (off.length) return off.slice(0, 2).map((item) => `${item.name}: ${containerNote(item)}`).join(', ') + (off.length > 2 ? `, and ${off.length - 2} more` : '')
  if (service.up) return ''
  return service.containers.length ? 'Its containers run, but /health does not answer.' : 'Its address does not answer, and no container here publishes its port.'
}

/** What to offer first for a service that is not well. */
export const fixOf = (service: Service): Action | undefined => {
  const actions = actionsOf(service)
  return actions.includes('start') ? 'start' : actions.find((action) => action === 'restart')
}

/** Null while nothing was measured. */
export function sumOf(containers: Container[], key: 'cpu' | 'mem'): number | null {
  const known = containers.map((item) => item[key]).filter((value) => value !== null)
  return known.length ? known.reduce((all, value) => all + value, 0) : null
}
