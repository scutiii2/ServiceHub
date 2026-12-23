export class ApiError extends Error {
  /** `status` 0: the server was not reached. */
  constructor(message: string, readonly status: number) {
    super(message)
    this.name = 'ApiError'
  }
}

export interface RequestOptions {
  method?: 'GET' | 'POST' | 'PUT' | 'DELETE'
  body?: unknown
  headers?: Record<string, string>
  timeoutMs?: number
}

/** The text of a FastAPI error: `detail` is a string, or a list when a field is wrong. */
function said(data: unknown): string | undefined {
  const detail = (data as { detail?: unknown } | null | undefined)?.detail
  if (typeof detail === 'string') return detail
  const message = Array.isArray(detail) ? detail[0]?.msg : undefined
  return typeof message === 'string' ? message.replace(/^Value error, /, '') : undefined
}

/** Sends JSON and turns every failure into an ApiError with a text for the user. */
export async function request<T>(path: string, { method = 'GET', body, headers, timeoutMs = 30_000 }: RequestOptions = {}): Promise<T> {
  const signal = AbortSignal.timeout(timeoutMs)
  let response: Response | undefined
  let text: string
  try {
    // Relative, so the page works below any proxy path.
    response = await fetch('api/' + path, {
      method,
      headers: { ...headers, ...(body !== undefined && { 'Content-Type': 'application/json' }) },
      body: body === undefined ? undefined : JSON.stringify(body),
      signal,
    })
    text = await response.text()
  } catch {
    throw new ApiError(signal.aborted ? 'The hub took too long to answer.' : 'The hub could not be reached.', response?.status ?? 0)
  }
  const { ok, status } = response
  let data: unknown
  try {
    data = text ? JSON.parse(text) : undefined
  } catch {
    throw new ApiError(`The hub sent an answer that could not be read (HTTP ${status}).`, status)
  }
  if (!ok) throw new ApiError(said(data) ?? `The request failed (HTTP ${status}).`, status)
  return data as T
}
