// Связь с сервером (REST API). Вход хранится в cookie, поэтому каждый запрос отправляется с credentials.
const BASE = process.env.NEXT_PUBLIC_API_URL || '' // пусто — тот же адрес, что и сайт

export class ApiError extends Error {
  constructor(status, data) {
    super(data?.code || 'error')
    this.status = status
    this.code = data?.code || 'error'
    this.data = data
  }
}

// Эти ответы значат «вход больше не действует» — сайт возвращается на экран входа.
const SESSION_ENDED = ['not_authenticated', 'access_disabled', 'tenant_disabled', 'outside_shift', 'subscription_expired']

async function request(method, path, body, extraHeaders = {}) {
  const res = await fetch(`${BASE}/api${path}`, {
    method,
    credentials: 'include',
    headers: { 'Content-Type': 'application/json', Accept: 'application/json', ...extraHeaders },
    body: ['POST', 'PUT', 'PATCH'].includes(method) ? JSON.stringify(body ?? {}) : undefined,
  })
  const data = res.status === 204 ? null : await res.json().catch(() => null)
  if (!res.ok) {
    const error = new ApiError(res.status, data)
    if (res.status === 401 && SESSION_ENDED.includes(error.code)) {
      window.dispatchEvent(new CustomEvent('session-ended', { detail: error.code }))
    }
    throw error
  }
  return data
}

export const api = {
  get: (path) => request('GET', path),
  post: (path, body, headers) => request('POST', path, body, headers),
  put: (path, body) => request('PUT', path, body),
  patch: (path, body) => request('PATCH', path, body),
  del: (path, headers) => request('DELETE', path, undefined, headers),
}
