import { useState } from 'react'
import { api } from './api'

export default function AuthForm({ onAuth }) {
  const [mode, setMode] = useState('login')
  const [form, setForm] = useState({ name: '', email: '', password: '' })
  const [error, setError] = useState('')
  const [busy, setBusy] = useState(false)
  const isSignup = mode === 'signup'

  const update = (e) => setForm({ ...form, [e.target.name]: e.target.value })

  async function submit(e) {
    e.preventDefault()
    setBusy(true)
    setError('')
    try {
      const body = isSignup ? form : { email: form.email, password: form.password }
      const data = await api(`/api/auth/${mode}`, { method: 'POST', body })
      onAuth(data)
    } catch (err) {
      setError(err.message)
    } finally {
      setBusy(false)
    }
  }

  return (
    <form className="card auth" onSubmit={submit} aria-labelledby="auth-title">
      <h2 id="auth-title">{isSignup ? 'Create account' : 'Log in'}</h2>
      {isSignup && (
        <label>
          Name
          <input name="name" value={form.name} onChange={update} autoComplete="name" required />
        </label>
      )}
      <label>
        Email
        <input name="email" type="email" value={form.email} onChange={update} autoComplete="email" required />
      </label>
      <label>
        Password
        <input
          name="password"
          type="password"
          value={form.password}
          onChange={update}
          autoComplete={isSignup ? 'new-password' : 'current-password'}
          minLength={8}
          required
        />
      </label>
      {error && (
        <p className="error" role="alert">
          {error}
        </p>
      )}
      <button type="submit" disabled={busy}>
        {busy ? 'Please wait…' : isSignup ? 'Sign up' : 'Log in'}
      </button>
      <button type="button" className="link" onClick={() => setMode(isSignup ? 'login' : 'signup')}>
        {isSignup ? 'Have an account? Log in' : 'New here? Create an account'}
      </button>
    </form>
  )
}
