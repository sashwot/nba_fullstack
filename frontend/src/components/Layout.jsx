import { Outlet, NavLink, useNavigate } from 'react-router-dom'
import useAuthStore from '../hooks/useAuth'
import toast from 'react-hot-toast'

const NAV = [
  { to: '/dashboard', icon: '⬡', label: 'Dashboard' },
  { to: '/predict', icon: '◎', label: 'Predict'   },
  { to: '/history', icon: '≡', label: 'History'   },
  { to: '/accuracy', icon: '◈', label: 'Accuracy' },
  { to: '/quality', icon: '▣', label: 'Quality' },
  { to: '/watchparty', icon: '◉', label: 'WatchParty' },
]

// Function: Layout
export default function Layout() {
  const { user, logout } = useAuthStore()
  const navigate = useNavigate()

  // Function: handleLogout
  const handleLogout = () => {
    logout()
    toast.success('Logged out')
    navigate('/login')
  }

  return (
    <div className="app-shell">
      {/* Sidebar */}
      <aside className="app-sidebar">
        {/* Logo */}
        <div className="app-logo" style={{ padding: '0 1.5rem 2rem', borderBottom: '1px solid var(--border)' }}>
          <div style={{ fontFamily: 'var(--font-display)', fontSize: 28, color: 'var(--accent)', letterSpacing: 2 }}>
            JASHNIX
          </div>
          <div style={{ fontSize: 11, color: 'var(--muted)', letterSpacing: 3, textTransform: 'uppercase', marginTop: 2 }}>
            Prediction Lab
          </div>
        </div>

        {/* Nav */}
        <nav className="app-nav" style={{ flex: 1, padding: '1.5rem 0' }}>
          {NAV.map(({ to, icon, label }) => (
            <NavLink key={to} to={to} end={to === '/dashboard'} className="app-nav-link" style={({ isActive }) => ({
              display: 'flex', alignItems: 'center', gap: 12,
              padding: '10px 1.5rem', fontSize: 14, fontWeight: 500,
              color: isActive ? 'var(--accent)' : 'var(--muted)',
              background: isActive ? 'rgba(230, 237, 243, 0.09)' : 'transparent',
              borderLeft: isActive ? '2px solid var(--accent)' : '2px solid transparent',
              transition: 'all 0.15s',
            })}>
              <span style={{ fontSize: 18 }}>{icon}</span>
              {label}
            </NavLink>
          ))}
        </nav>

        {/* User */}
        <div className="app-user" style={{ padding: '1rem 1.5rem', borderTop: '1px solid var(--border)' }}>
          <div style={{ fontSize: 13, color: 'var(--muted)', marginBottom: 4 }}>Signed in as</div>
          <div style={{ fontSize: 14, fontWeight: 500, marginBottom: 12, overflow: 'hidden', textOverflow: 'ellipsis' }}>
            {user?.username}
          </div>
          <button onClick={handleLogout} style={{
            width: '100%', padding: '8px', fontSize: 13,
            background: 'transparent', color: 'var(--muted)',
            border: '1px solid var(--border)', borderRadius: 6,
            transition: 'all 0.15s',
          }}
          onMouseEnter={e => { e.target.style.color = 'var(--danger)'; e.target.style.borderColor = 'var(--danger)' }}
          onMouseLeave={e => { e.target.style.color = 'var(--muted)'; e.target.style.borderColor = 'var(--border)' }}>
            Sign out
          </button>
        </div>
      </aside>

      {/* Main */}
      <main className="app-main">
        <Outlet />
      </main>
    </div>
  )
}
