import { useState } from 'react'

export function Btn({ variant = 'primary', children, style, loading, ...props }) {
  return (
    <button
      style={{
        display: 'inline-flex',
        alignItems: 'center',
        gap: 8,
        padding: '9px 18px',
        borderRadius: 8,
        border: variant === 'ghost' ? '1px solid rgba(255,255,255,0.14)' : 'none',
        fontSize: 14,
        fontWeight: 500,
        cursor: loading ? 'default' : 'pointer',
        transition: 'opacity .15s, transform .1s',
        fontFamily: 'var(--font-body)',
        background: variant === 'primary' ? 'var(--danger)' : 'transparent',
        color: variant === 'primary' ? '#fff' : 'var(--muted)',
        opacity: loading ? 0.6 : 1,
        ...style,
      }}
      disabled={loading}
      {...props}
    >
      {loading ? <Spinner size={14} /> : children}
    </button>
  )
}

export function Input({ label, error, style, ...props }) {
  return (
    <div style={{ marginBottom: 14 }}>
      {label && (
        <label style={{
          display: 'block',
          fontSize: 12,
          color: 'var(--muted)',
          marginBottom: 6,
          fontWeight: 600,
          textTransform: 'uppercase',
          letterSpacing: '0.07em',
        }}>
          {label}
        </label>
      )}
      <input
        style={{
          width: '100%',
          background: 'var(--surface)',
          border: `1px solid ${error ? 'var(--danger)' : 'rgba(255,255,255,0.12)'}`,
          borderRadius: 8,
          padding: '10px 12px',
          color: 'var(--text)',
          fontSize: 14,
          outline: 'none',
          transition: 'border-color .15s',
          ...style,
        }}
        {...props}
      />
      {error && <p style={{ fontSize: 12, color: 'var(--danger)', marginTop: 4 }}>{error}</p>}
    </div>
  )
}

export function Card({ children, style, onClick, hover }) {
  const [hov, setHov] = useState(false)
  return (
    <div
      onClick={onClick}
      onMouseEnter={() => setHov(true)}
      onMouseLeave={() => setHov(false)}
      style={{
        background: 'var(--card)',
        border: `1px solid ${hov && hover ? 'rgba(255,255,255,0.18)' : 'rgba(255,255,255,0.09)'}`,
        borderRadius: 8,
        padding: '1rem 1.25rem',
        cursor: onClick ? 'pointer' : 'default',
        transition: 'border-color .15s',
        ...style,
      }}
    >
      {children}
    </div>
  )
}

export function Avatar({ name = '?', color = '#E24B4A', size = 32 }) {
  const initials = name.split(' ').map(w => w[0]).join('').toUpperCase().slice(0, 2)
  return (
    <div style={{
      width: size,
      height: size,
      borderRadius: '50%',
      background: color,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      fontSize: size * 0.35,
      fontWeight: 700,
      color: '#fff',
      flexShrink: 0,
    }}>
      {initials}
    </div>
  )
}

export function Spinner({ size = 20, color = 'var(--danger)' }) {
  return (
    <svg width={size} height={size} viewBox="0 0 24 24" fill="none" style={{ animation: 'spin .8s linear infinite' }}>
      <circle cx="12" cy="12" r="10" stroke={color} strokeWidth="3" strokeOpacity=".2" />
      <path d="M12 2a10 10 0 0 1 10 10" stroke={color} strokeWidth="3" strokeLinecap="round" />
    </svg>
  )
}

export function PlatformBadge({ platform }) {
  const map = {
    youtube: { label: 'YouTube TV', color: '#ff5656', bg: 'rgba(248,81,73,0.12)' },
    roku: { label: 'Roku TV', color: '#58a6ff', bg: 'rgba(88,166,255,0.12)' },
    prime: { label: 'Prime Video', color: '#f0b45b', bg: 'rgba(240,180,91,0.12)' },
  }
  const p = map[platform] || { label: platform, color: 'var(--muted)', bg: 'var(--surface)' }
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, padding: '2px 8px', borderRadius: 4, fontSize: 11, fontWeight: 700, color: p.color, background: p.bg }}>
      {p.label}
    </span>
  )
}

export function LiveDot() {
  return (
    <span style={{ display: 'inline-flex', alignItems: 'center', gap: 5, background: 'var(--danger)', color: '#fff', fontSize: 10, fontWeight: 700, padding: '2px 7px', borderRadius: 4, letterSpacing: '0.06em' }}>
      <span style={{ width: 5, height: 5, borderRadius: '50%', background: '#fff', animation: 'pulse 1.2s infinite' }} />
      LIVE
    </span>
  )
}

export function Toast({ message }) {
  if (!message) return null
  return (
    <div style={{
      position: 'fixed',
      bottom: 24,
      left: '50%',
      transform: 'translateX(-50%)',
      background: '#161b22',
      border: '1px solid rgba(255,255,255,0.14)',
      color: 'var(--text)',
      padding: '10px 20px',
      borderRadius: 8,
      fontSize: 13,
      zIndex: 999,
    }}>
      {message}
    </div>
  )
}
