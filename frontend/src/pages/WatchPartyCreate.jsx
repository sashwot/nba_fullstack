import { useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { createParty, getErrorMessage } from '../api/client'
import { Btn, Card, Input } from '../components/WatchPartyUI'

const SPORTS = [
  { id: 'basketball', label: 'Basketball', icon: '🏀' },
  { id: 'football', label: 'Football', icon: '🏈' },
  { id: 'baseball', label: 'Baseball', icon: '⚾' },
  { id: 'mma', label: 'MMA / UFC', icon: '🥊' },
  { id: 'soccer', label: 'Soccer', icon: '⚽' },
  { id: 'golf', label: 'Golf', icon: '⛳' },
]

const PLATFORMS = [
  { id: 'youtube', label: 'YouTube TV', sub: 'Live sports', icon: '📺', color: '#ff5656' },
  { id: 'roku', label: 'Roku TV', sub: 'All channels', icon: '🎬', color: '#58a6ff' },
  { id: 'prime', label: 'Prime Video', sub: 'Amazon sports', icon: '🛒', color: '#f0b45b' },
]

// Function: WatchPartyCreate
export default function WatchPartyCreate() {
  const [name, setName] = useState('')
  const [sport, setSport] = useState('basketball')
  const [platform, setPlatform] = useState('')
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  // Function: submit
  const submit = async (event) => {
    event.preventDefault()
    if (!platform) {
      setError('Please choose a streaming platform')
      return
    }
    setLoading(true)
    setError('')
    try {
      const res = await createParty({ name, sport, platform })
      navigate(`/watchparty/${res.data.id}`)
    } catch (err) {
      setError(getErrorMessage(err, 'Failed to create party'))
      setLoading(false)
    }
  }

  return (
    <div style={{ maxWidth: 560 }}>
      <button onClick={() => navigate('/watchparty')} style={{ background: 'none', border: 'none', color: 'var(--muted)', fontSize: 14, marginBottom: 16 }}>
        Back to WatchParty
      </button>
      <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 34, marginBottom: 16 }}>Create a Party</h1>

      <form onSubmit={submit}>
        <Card style={{ marginBottom: 14 }}>
          <Input label="Party name" placeholder="e.g. Friday Lakers game" value={name} onChange={e => setName(e.target.value)} required />

          <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 10 }}>Choose sport</div>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 8, marginBottom: 16 }}>
            {SPORTS.map(item => (
              <button key={item.id} type="button" onClick={() => setSport(item.id)} style={{
                display: 'flex',
                alignItems: 'center',
                gap: 6,
                padding: '6px 12px',
                borderRadius: 20,
                fontSize: 13,
                border: `1px solid ${sport === item.id ? 'var(--danger)' : 'rgba(255,255,255,0.12)'}`,
                background: sport === item.id ? 'rgba(248,81,73,0.12)' : 'transparent',
                color: sport === item.id ? 'var(--danger)' : 'var(--muted)',
              }}>
                {item.icon} {item.label}
              </button>
            ))}
          </div>

          <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 10 }}>Streaming platform</div>
          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(130px, 1fr))', gap: 10 }}>
            {PLATFORMS.map(item => (
              <button key={item.id} type="button" onClick={() => setPlatform(item.id)} style={{
                background: platform === item.id ? 'var(--surface)' : 'transparent',
                border: `1.5px solid ${platform === item.id ? item.color : 'rgba(255,255,255,0.12)'}`,
                borderRadius: 8,
                padding: '0.9rem 0.5rem',
                textAlign: 'center',
                color: platform === item.id ? item.color : 'var(--text)',
              }}>
                <div style={{ fontSize: 22, marginBottom: 5 }}>{item.icon}</div>
                <div style={{ fontSize: 12, fontWeight: 700 }}>{item.label}</div>
                <div style={{ fontSize: 10, color: 'var(--muted)', marginTop: 2 }}>{item.sub}</div>
              </button>
            ))}
          </div>
        </Card>

        {error && <p style={{ color: 'var(--danger)', fontSize: 13, marginBottom: 12 }}>{error}</p>}
        <Btn type="submit" loading={loading} style={{ width: '100%', justifyContent: 'center' }}>Create Party</Btn>
      </form>
    </div>
  )
}
