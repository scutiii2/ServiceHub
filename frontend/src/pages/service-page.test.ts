import { flushPromises, mount } from '@vue/test-utils'
import { beforeAll, beforeEach, expect, test, vi } from 'vitest'
import { createMemoryHistory } from 'vue-router'
import type { Api, Service } from '../api/api'
import { apiKey } from '../api/api'
import { ApiError } from '../api/http'
import App from '../App.vue'
import { createAppRouter } from '../router'

beforeAll(() => {
  // jsdom has no modal dialogs, popovers or resize observer.
  HTMLDialogElement.prototype.showModal = function () { this.setAttribute('open', '') }
  HTMLElement.prototype.showPopover = HTMLElement.prototype.hidePopover = () => {}
  vi.stubGlobal('ResizeObserver', class { observe() {} unobserve() {} disconnect() {} })
})
beforeEach(() => localStorage.clear())

const service: Service = {
  id: 'a', name: 'Bard', url: 'http://x:1', admin_path: '/admin/', open_url: '', direct: false, new_tab: false,
  up: true, kind: 'compose', state: 'running', members: ['api', 'lb'], project: 'bard',
}

async function open(fields: Partial<Service> = {}, api: Partial<Api> = {}, path = '/') {
  const router = createAppRouter(createMemoryHistory())
  const all: Partial<Api> = { listServices: async () => [{ ...service, ...fields }], getConfig: async () => ({ control_enabled: true }), ...api }
  await router.push(path)
  const page = mount(App, { attachTo: document.body, global: { plugins: [router], provide: { [apiKey as symbol]: all as Api } } })
  await flushPromises()
  return { page, router }
}

test('the hub opens the last service, and the overview when that one is gone', async () => {
  localStorage.setItem('hub.sel', 'a')
  const { page } = await open()
  expect(page.get('iframe').attributes('src')).toBe('s/a/admin/')
  expect(page.get('.members').text()).toBe('apilb')
  page.unmount()

  localStorage.setItem('hub.sel', 'gone')
  const { page: second, router } = await open()
  expect([router.currentRoute.value.path, localStorage.getItem('hub.sel')]).toEqual(['/overview', null])
  second.unmount()
})

test('a service that is down, or refuses frames, is not put in the frame', async () => {
  const { page } = await open({ up: false }, {}, '/services/a')
  expect(page.find('iframe').exists()).toBe(false)
  await page.findAll('button').find((button) => button.text() === 'Open anyway')!.trigger('click')
  expect(page.find('iframe').exists()).toBe(true)
  page.unmount()

  const { page: second } = await open({ new_tab: true, open_url: 'http://box:1' }, {}, '/services/a')
  expect(second.find('iframe').exists()).toBe(false)
  expect(second.get('a.primary').attributes('href')).toBe('http://box:1/admin/')
  second.unmount()
})

test('stopping asks for the password and keeps the dialog open when it is wrong', async () => {
  const control = vi.fn(async () => { throw new ApiError('wrong password', 401) })
  const { page } = await open({}, { control }, '/services/a')
  await page.get('[aria-label="Stop Bard"]').trigger('click')
  const dialog = page.findAll('dialog').find((item) => item.text().includes('Stop Bard?'))!
  await dialog.get('form').trigger('submit')
  expect(control).not.toHaveBeenCalled()
  await dialog.get('input').setValue('nope')
  await dialog.get('form').trigger('submit')
  await flushPromises()
  expect(control).toHaveBeenCalledWith('a', 'stop', 'nope')
  expect(dialog.get('[role=alert]').text()).toBe('wrong password')
  page.unmount()
})

test('without an admin password the dialog leads to setup', async () => {
  const { page } = await open({}, { getConfig: async () => ({ control_enabled: false }) }, '/services/a')
  await page.get('[aria-label="Stop Bard"]').trigger('click')
  expect(page.get('a[href="setup"]').text()).toBe('Set password')
  page.unmount()
})
