// Tiny hash router: "#/login" -> "login", anything else -> "match".
// Hash routes need no server fallback (nginx/WhiteNoise only ever serve "/").
export const ROUTES = ['match', 'login']

export function parseRoute(hash) {
  const name = String(hash || '')
    .replace(/^#\/?/, '')
    .split(/[?/]/)[0]
  return ROUTES.includes(name) ? name : 'match'
}

export function hrefFor(route) {
  return route === 'match' ? '#/' : `#/${route}`
}
