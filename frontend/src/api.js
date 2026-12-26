// Small fetch wrapper: adds the Bearer token and turns error responses into readable messages.
const TOKEN_KEY = 'kb_token'

export const getToken = () => localStorage.getItem(TOKEN_KEY)
export const setToken = (t) => (t ? localStorage.setItem(TOKEN_KEY, t) : localStorage.removeItem(TOKEN_KEY))

export class ApiError extends Error {
  constructor(status, message) {
    super(message)
    this.status = status
  }
}

function errorMessage(body, status) {
  if (!body || typeof body !== 'object') return `Request failed (${status})`
  if (body.detail) return body.detail
  const first = Object.entries(body)[0]
  if (first) return `${first[0]}: ${[].concat(first[1]).join(' ')}`
  return `Request failed (${status})`
}

export async function api(path, { method = 'GET', body } = {}) {
  const headers = { Accept: 'application/json' }
  if (body !== undefined) headers['Content-Type'] = 'application/json'
  const token = getToken()
  if (token) headers.Authorization = `Bearer ${token}`
  const res = await fetch(path, { method, headers, body: body === undefined ? undefined : JSON.stringify(body) })
  const data = await res.json().catch(() => null)
  if (!res.ok) throw new ApiError(res.status, errorMessage(data, res.status))
  return data
}
