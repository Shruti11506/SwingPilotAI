import { useState } from 'react'
import { Link, useNavigate } from 'react-router-dom'
import { useAuth } from '../contexts/AuthContext'

const API = import.meta.env.VITE_API_URL ?? ''

export default function Register() {
  const { login } = useAuth()
  const navigate = useNavigate()
  const [fullName, setFullName] = useState('')
  const [email, setEmail] = useState('')
  const [password, setPassword] = useState('')
  const [confirm, setConfirm] = useState('')
  const [error, setError] = useState<string | null>(null)
  const [loading, setLoading] = useState(false)

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError(null)
    if (password !== confirm) {
      setError('Passwords do not match.')
      return
    }
    if (password.length < 8) {
      setError('Password must be at least 8 characters.')
      return
    }
    setLoading(true)
    try {
      const res = await fetch(`${API}/api/v1/auth/register`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ email, password, full_name: fullName || null }),
      })
      const data = await res.json()
      if (!res.ok) {
        setError(data.detail ?? 'Registration failed.')
        return
      }
      login(data.access_token, data.user)
      navigate('/', { replace: true })
    } catch {
      setError('Could not reach the server. Please try again.')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div className="min-h-screen flex items-center justify-center bg-base">
      <div className="w-full max-w-sm">
        {/* Logo / wordmark */}
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-2 mb-3">
            <span className="text-2xl font-bold text-content tracking-tight">SwingPilot</span>
            <span className="text-2xl font-bold text-accent tracking-tight">AI</span>
          </div>
          <p className="text-sm text-content-muted">Scan smarter. Validate setups. Control risk.</p>
        </div>

        {/* Card */}
        <div className="bg-surface border border-line rounded-lg shadow p-8 space-y-5">
          <h1 className="text-lg font-semibold text-content">Create your account</h1>

          {error && (
            <div className="rounded border border-bear/30 bg-bear/5 px-4 py-3 text-sm text-bear">
              {error}
            </div>
          )}

          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label className="block text-sm font-medium text-content-muted mb-1.5">
                Full name <span className="text-content-faint font-normal">(optional)</span>
              </label>
              <input
                type="text"
                value={fullName}
                onChange={e => setFullName(e.target.value)}
                className="w-full rounded border border-line bg-surface-raised px-3 py-2 text-sm text-content placeholder-content-faint focus:outline-none focus:ring-2 focus:ring-accent/45 focus:ring-offset-2 focus:ring-offset-surface"
                placeholder="Jane Doe"
                autoComplete="name"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-content-muted mb-1.5">
                Email
              </label>
              <input
                type="email"
                required
                value={email}
                onChange={e => setEmail(e.target.value)}
                className="w-full rounded border border-line bg-surface-raised px-3 py-2 text-sm text-content placeholder-content-faint focus:outline-none focus:ring-2 focus:ring-accent/45 focus:ring-offset-2 focus:ring-offset-surface"
                placeholder="you@example.com"
                autoComplete="email"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-content-muted mb-1.5">
                Password
              </label>
              <input
                type="password"
                required
                value={password}
                onChange={e => setPassword(e.target.value)}
                className="w-full rounded border border-line bg-surface-raised px-3 py-2 text-sm text-content placeholder-content-faint focus:outline-none focus:ring-2 focus:ring-accent/45 focus:ring-offset-2 focus:ring-offset-surface"
                placeholder="At least 8 characters"
                autoComplete="new-password"
              />
            </div>

            <div>
              <label className="block text-sm font-medium text-content-muted mb-1.5">
                Confirm password
              </label>
              <input
                type="password"
                required
                value={confirm}
                onChange={e => setConfirm(e.target.value)}
                className="w-full rounded border border-line bg-surface-raised px-3 py-2 text-sm text-content placeholder-content-faint focus:outline-none focus:ring-2 focus:ring-accent/45 focus:ring-offset-2 focus:ring-offset-surface"
                placeholder="••••••••"
                autoComplete="new-password"
              />
            </div>

            <button
              type="submit"
              disabled={loading}
              className="w-full rounded bg-accent hover:bg-accent-deep disabled:opacity-50 py-2 px-4 text-sm font-semibold text-white transition-colors duration-150"
            >
              {loading ? 'Creating account…' : 'Create account'}
            </button>
          </form>

          <p className="text-center text-sm text-content-faint">
            Already have an account?{' '}
            <Link to="/login" className="text-accent hover:text-accent-deep font-medium hover:underline">
              Sign in
            </Link>
          </p>
        </div>
      </div>
    </div>
  )
}
