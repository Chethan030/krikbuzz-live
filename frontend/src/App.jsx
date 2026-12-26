import { useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'
import AuthForm from './AuthForm'
import LiveMatch from './LiveMatch'

export default function App() {
  const [user, setUser] = useState(null)
  const [loading, setLoading] = useState(Boolean(getToken()))
  const [health, setHealth] = useState('checking')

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

  function onAuth({ token, user }) {
    setToken(token)
    setUser(user)
  }

  function logout() {
    setToken(null)
    setUser(null)
  }

  return (
    <>
      <header className="topbar">
        <h1>Krikbuzz Live</h1>
        <span className={`pill ${health === 'ok' ? 'ok' : 'bad'}`} aria-live="polite">
          Server: {health}
        </span>
      </header>
      <main>
        {loading ? (
          <p aria-busy="true">Loading…</p>
        ) : user ? (
          <>
            <div className="userbar">
              <p>
                Hi <strong>{user.name}</strong> <span className="muted small">({user.role})</span>
              </p>
              <button className="link" onClick={logout}>
                Log out
              </button>
            </div>
            <LiveMatch matchId="demo" user={user} />
          </>
        ) : (
          <>
            <LiveMatch matchId="demo" user={null} />
            <AuthForm onAuth={onAuth} />
          </>
        )}
      </main>
    </>
  )
}
