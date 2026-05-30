import { useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { register } from '../api/client'
import useAuthStore from '../hooks/useAuth'
import toast from 'react-hot-toast'

// Function: Register
export default function Register() {
  const [form, setForm]     = useState({ email: '', username: '', password: '' })
  const [loading, setLoading] = useState(false)
  const { setAuth } = useAuthStore()
  const navigate = useNavigate()
  const [searchParams] = useSearchParams()
  const redirectParam = searchParams.get('redirect') || '/dashboard'
  const redirect = redirectParam.startsWith('/') && !redirectParam.startsWith('//') ? redirectParam : '/dashboard'

  // Function: handleSubmit
  const handleSubmit = async (e) => {
    e.preventDefault()
    setLoading(true)
    try {
      const { data } = await register(form)
      setAuth(data.user, data.access_token)
      toast.success(`Welcome, ${data.user.username}!`)
      navigate(redirect)
    } catch (err) {
      toast.error(err.response?.data?.detail || 'Registration failed')
    } finally {
      setLoading(false)
    }
  }

  return (
    <div style={{
      minHeight: '100vh', display: 'flex',
      alignItems: 'center', justifyContent: 'center',
      background: 'var(--bg)',
    }}>
      <div className="fade-up" style={{
        width: '100%', maxWidth: 400,
        background: 'var(--card)', border: '1px solid var(--border)',
        borderRadius: 12, padding: '2.5rem',
      }}>
        <div style={{ fontFamily: 'var(--font-display)', fontSize: 36, color: 'var(--accent)', letterSpacing: 2, marginBottom: 4 }}>
          Jashnix
        </div>
        <div style={{ fontSize: 11, color: 'var(--muted)', letterSpacing: 3, textTransform: 'uppercase', marginBottom: '2rem' }}>
          Prediction Lab
        </div>

        <h1 style={{ fontSize: 22, fontWeight: 600, marginBottom: '1.5rem' }}>Create account</h1>

        <form onSubmit={handleSubmit}>
          <label style={labelStyle}>Email</label>
          <input type="email" required placeholder="you@example.com"
            value={form.email} onChange={e => setForm({...form, email: e.target.value})}
            style={inputStyle} />

          <label style={labelStyle}>Username</label>
          <input type="text" required placeholder="yourname"
            value={form.username} onChange={e => setForm({...form, username: e.target.value})}
            style={inputStyle} />

          <label style={labelStyle}>Password</label>
          <input type="password" required placeholder="••••••••" minLength={8}
            value={form.password} onChange={e => setForm({...form, password: e.target.value})}
            style={inputStyle} />

          <button type="submit" disabled={loading} style={btnStyle}>
            {loading ? 'Creating...' : 'Create account →'}
          </button>
        </form>

        <p style={{ marginTop: '1.5rem', fontSize: 13, color: 'var(--muted)', textAlign: 'center' }}>
          Already have an account?{' '}
          <Link to={`/login?redirect=${encodeURIComponent(redirect)}`} style={{ color: 'var(--accent)' }}>Sign in</Link>
        </p>
      </div>
    </div>
  )
}

const labelStyle = {
  display: 'block', fontSize: 12, color: 'var(--muted)',
  textTransform: 'uppercase', letterSpacing: 1, marginBottom: 6, marginTop: '1rem'
}
const inputStyle = {
  width: '100%', padding: '10px 14px', fontSize: 14,
  background: 'var(--surface)', border: '1px solid var(--border)',
  borderRadius: 8, color: 'var(--text)', outline: 'none',
}
const btnStyle = {
  width: '100%', marginTop: '1.5rem', padding: '12px',
  background: 'var(--accent)', color: '#000',
  border: 'none', borderRadius: 8, fontSize: 15, fontWeight: 600,
}
