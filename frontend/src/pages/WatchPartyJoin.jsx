import { useState } from 'react'
import { useNavigate, useSearchParams } from 'react-router-dom'
import { getErrorMessage, joinParty } from '../api/client'
import { Btn, Card, Input } from '../components/WatchPartyUI'

// Function: WatchPartyJoin
export default function WatchPartyJoin() {
  const [searchParams] = useSearchParams()
  const [code, setCode] = useState(() => (searchParams.get('code') || '').toUpperCase())
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const navigate = useNavigate()

  // Function: submit
  const submit = async (event) => {
    event.preventDefault()
    setLoading(true)
    setError('')
    try {
      const res = await joinParty(code.trim().toUpperCase())
      navigate(`/watchparty/${res.data.id}`)
    } catch (err) {
      setError(getErrorMessage(err, 'Invalid invite code'))
      setLoading(false)
    }
  }

  return (
    <div style={{ maxWidth: 420 }}>
      <button onClick={() => navigate('/watchparty')} style={{ background: 'none', border: 'none', color: 'var(--muted)', fontSize: 14, marginBottom: 16 }}>
        Back to WatchParty
      </button>
      <Card>
        <div style={{ textAlign: 'center', marginBottom: '1.5rem' }}>
          <div style={{ fontSize: 40, marginBottom: 8 }}>🔑</div>
          <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 30 }}>Join a Party</h1>
          <p style={{ color: 'var(--muted)', fontSize: 14 }}>
            {code ? 'Your invite code is ready. Join when you are signed in.' : 'Enter the invite code your friend shared.'}
          </p>
        </div>
        <form onSubmit={submit}>
          <Input
            label="Invite code"
            placeholder="e.g. NBA-4829"
            value={code}
            onChange={e => setCode(e.target.value.toUpperCase())}
            style={{ fontFamily: 'monospace', letterSpacing: '0.1em', textTransform: 'uppercase', textAlign: 'center', fontSize: 18 }}
            required
          />
          {error && <p style={{ color: 'var(--danger)', fontSize: 13, marginBottom: 12 }}>{error}</p>}
          <Btn type="submit" loading={loading} style={{ width: '100%', justifyContent: 'center' }}>Join Party</Btn>
        </form>
      </Card>
    </div>
  )
}
