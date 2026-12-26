import { useEffect, useState } from 'react'
import { api, getToken, setToken } from './api'
import AuthForm from './AuthForm'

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
          <section className="card">
            <h2>Welcome, {user.name}</h2>
            <p>
              Signed in as {user.email} ({user.role})
            </p>
            <button onClick={logout}>Log out</button>
          </section>
        ) : (
          <AuthForm onAuth={onAuth} />
        )}
      </main>
    </>
  )
}
