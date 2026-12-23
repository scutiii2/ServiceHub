import { expect, test } from 'vitest'
import type { Container, Service } from '../api/api'
import { ago, memText } from '../lib/format'
import { linesOf } from './logs'
import { containerNote, fixOf, projectsOf, reasonOf, sumOf, worstOf } from './project'

const box = (fields: Partial<Container> = {}): Container => ({ name: 'c', state: 'exited', exit_code: 0, oom: false, since: null, cpu: null, mem: null, ...fields })
const make = (fields: Partial<Service>): Service => ({
  id: 'a', name: 'A', url: 'http://x:1', admin_path: '/', open_url: '', direct: false, new_tab: false,
  up: true, kind: 'compose', state: 'running', members: [], project: 'p', containers: [], since: null, ...fields,
})

test('services of one compose project are one project, and the worst one speaks for it', () => {
  const all = projectsOf([make({ id: 'a' }), make({ id: 'b', up: false }), make({ id: 'c', name: 'C', project: 'q' }), make({ id: 'd', name: 'D', kind: null, project: null })])
  expect(all.map(({ name, services }) => [name, services.length])).toEqual([['p', 2], ['C', 1], ['D', 1]])
  expect(worstOf(all[0]).id).toBe('b')
})

test('a container says why it is off', () => {
  expect([box(), box({ exit_code: 143 }), box({ exit_code: 137 }), box({ exit_code: 137, oom: true }), box({ exit_code: 3 }), box({ state: 'created' }), box({ state: 'restarting' }), box({ state: 'running' })].map(containerNote))
    .toEqual(['Stopped', 'Stopped', 'Killed', 'Ran out of memory', 'Failed with exit code 3', 'Never started', 'Restarting', ''])
  expect(reasonOf(make({ containers: [box(), box(), box()] }))).toBe('c: Stopped, c: Stopped, and 1 more')
  expect(reasonOf(make({ up: false, containers: [box({ state: 'running' })] }))).toContain('/health does not answer')
})

test('it offers Start, Restart when everything runs, and nothing without a container', () => {
  expect([make({ up: false, state: 'partial' }), make({ up: false }), make({ up: false, kind: 'missing', state: 'missing' })].map(fixOf)).toEqual(['start', 'restart', undefined])
})

test('times and sizes stay readable, and an unknown value is not zero', () => {
  const now = 1e12
  expect([0, 30, 3600 * 5, 3600 * 24 * 3].map((seconds) => ago(now - seconds * 1000, now))).toEqual(['less than a minute', 'less than a minute', '5 h', '3 days'])
  expect(ago(Date.parse('0001-01-01T00:00:00Z'))).toBe('')
  expect([sumOf([box()], 'mem'), sumOf([box({ mem: 2 }), box(), box({ mem: 3 })], 'mem')]).toEqual([null, 5])
  expect([memText(null), memText(5 * 1024 ** 2), memText(2 * 1024 ** 3)]).toEqual(['', '5 MB', '2.0 GB'])
})

test('log lines lose their stamp and colours, and errors stand out', () => {
  const lines = linesOf('2026-12-23T10:00:00.123456789Z \x1b[31mERROR\x1b[0m no model\n2026-12-23T10:00:01Z warning: slow\nplain\n')
  expect(lines.map(({ text, tone }) => [text, tone])).toEqual([['ERROR no model', 'fail'], ['warning: slow', 'part'], ['plain', undefined]])
  expect(lines[0].time).toMatch(/^\d\d:\d\d:\d\d$/)
})
