import { expect, test } from 'vitest'
import type { Service } from '../api/api'
import { actionsOf, pageUrl, statusOf } from './service'

const make = (fields: Partial<Service>): Service => ({
  id: 'a', name: 'A', url: 'http://x:1', admin_path: '/admin/', open_url: '', direct: false, new_tab: false,
  up: true, kind: 'container', state: 'running', members: ['a'], project: null, containers: [], since: null, ...fields,
})

test('the state and the actions follow the containers, or only /health without them', () => {
  const see = (fields: Partial<Service>) => [statusOf(make(fields)).text, actionsOf(make(fields)).join()]
  expect(see({})).toEqual(['Running', 'stop,restart'])
  expect(see({ up: false })).toEqual(['Not answering', 'stop,restart'])
  expect(see({ state: 'exited', up: false })).toEqual(['Stopped', 'start'])
  expect(see({ kind: 'compose', state: 'partial' })).toEqual(['Degraded', 'start,stop,restart'])
  expect(see({ kind: 'compose', state: 'partial', up: false })).toEqual(['Not answering', 'start,stop,restart'])
  expect(statusOf(make({ kind: 'compose', state: 'partial', up: false })).tone).toBe('fail')
  expect(see({ kind: 'missing', state: 'missing' })).toEqual(['Online', ''])
  expect(see({ kind: null, state: null, up: false })).toEqual(['Offline', ''])
})

test('the page goes through the proxy, unless the service opens directly', () => {
  expect(pageUrl(make({ open_url: 'http://box:1' }))).toBe('s/a/admin/')
  expect(pageUrl(make({ direct: true }))).toBe('http://x:1/admin/')
  expect(pageUrl(make({ new_tab: true, open_url: 'http://box:1' }))).toBe('http://box:1/admin/')
})
