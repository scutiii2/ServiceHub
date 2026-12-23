import { afterEach, expect, test, vi } from 'vitest'
import { hubApi } from './hub'

afterEach(() => vi.unstubAllGlobals())
const answer = (status: number, body: string) => {
  const send = vi.fn(async (..._: unknown[]) => new Response(status === 204 ? null : body, { status }))
  vi.stubGlobal('fetch', send)
  return send
}

test('an error shows what the hub said, for one text and for a wrong field', async () => {
  answer(401, '{"detail":"wrong password"}')
  await expect(hubApi().control('a', 'stop', 'x')).rejects.toMatchObject({ message: 'wrong password', status: 401 })
  answer(422, '{"detail":[{"msg":"Value error, url must be http(s)://host[:port]"}]}')
  await expect(hubApi().listServices()).rejects.toThrow(/^url must be/)
  answer(500, '<h1>')
  await expect(hubApi().listServices()).rejects.toThrow('could not be read (HTTP 500)')
})

test('addresses are relative and the password goes only in the header', async () => {
  const send = answer(204, '')
  await hubApi().control('a', 'stop', 'secret')
  expect(send).toHaveBeenCalledWith('api/services/a/stop', expect.objectContaining({ headers: { 'X-Hub-Password': 'secret' }, body: undefined }))
})
