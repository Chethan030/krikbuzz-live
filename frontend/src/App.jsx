import { useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'
import AuthForm from './AuthForm'
import LiveMatch from './LiveMatch'
import Loader from './Loader'
import SketchBackdrop from './SketchBackdrop'
import { hrefFor, parseRoute } from './route'

function useHashRoute() {
  const [route, setRoute] = useState(() => parseRoute(window.location.hash))
  useEffect(() => {
    const onHash = () => setRoute(parseRoute(window.location.hash))
    window.addEventListener('hashchange', onHash)
    return () => window.removeEventListener('hashchange', onHash)
  }, [])
  return route
}

function go(route) {
  window.location.hash = hrefFor(route)
}

function UserIcon() {
  return (
    <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
      <circle cx="12" cy="8" r="4" fill="none" stroke="currentColor" strokeWidth="2" />
      <path d="M4 21c0-4.4 3.6-7 8-7s8 2.6 8 7" fill="none" stroke="currentColor" strokeWidth="2" />
    </svg>
  )
}

export default function App() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(getToken()))
  const [health, setHealth] = useState('checking')
  const route = useHashRoute()

  useEffect(() => {
    api('/api/health')
      .then((d) => setHealth(d.status))
      .catch(() => setHealth('down'))
    if (getToken()) {
      api('/api/auth/me')
        .then((d) => setUser(d.user))
        .catch(() => setToken(null))
        .finally(() => setLoading(false))
    }
  }, [])

  // Already logged in? The login page has nothing to do, so go back to the match.
  useEffect(() => {
    if (user && route === 'login') go('match')
  }, [user, route])

  function onAuth({ token, user }) {
    setToken(token)
    setUser(user)
    go('match')
  }

  function logout() {
    setToken(null)
    setUser(null)
  }

  return (
    <>
      <SketchBackdrop />
      <header className="topbar">
        <a className="brand" href={hrefFor('match')}>
          Krikbuzz Live
        </a>
        <nav className="nav" aria-label="Main">
          <span className={`pill ${health === 'ok' ? 'ok' : 'bad'}`} aria-live="polite">
            <span className="pill-label">Server: </span>
            {health}
          </span>
          {loading ? null : user ? (
            <>
              <span className="nav-user">
                <UserIcon />
                <span>
                  {user.name} <span className="nav-role">({user.role})</span>
                </span>
              </span>
              <button className="nav-btn" onClick={logout}>
                Log out
              </button>
            </>
          ) : (
            <a className="nav-btn" href={hrefFor('login')} aria-current={route === 'login' ? 'page' : undefined}>
              <UserIcon />
              <span className="nav-label">Log in</span>
            </a>
          )}
        </nav>
      </header>
      <main>
        {loading ? (
          <Loader label="Loading…" />
        ) : route === 'login' && !user ? (
          <section className="login-page">
            <AuthForm onAuth={onAuth} />
            <a className="back" href={hrefFor('match')}>
              ← Back to the match
            </a>
          </section>
        ) : (
          <LiveMatch matchId="demo" user={user} />
        )}
      </main>
    </>
  )
}
