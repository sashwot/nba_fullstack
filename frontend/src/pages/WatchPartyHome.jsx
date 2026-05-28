import { useEffect, useState } from 'react'
import { useNavigate } from 'react-router-dom'
import { listParties } from '../api/client'
import useAuthStore from '../hooks/useAuth'
import { Avatar, Btn, Card, LiveDot, PlatformBadge, Spinner } from '../components/WatchPartyUI'

const SPORT_ICONS = {
  basketball: '🏀',
  football: '🏈',
  baseball: '⚾',
  mma: '🥊',
  soccer: '⚽',
  golf: '⛳',
  other: '🏆',
}

// Function: WatchPartyHome
export default function WatchPartyHome() {
  const [parties, setParties] = useState([])
  const [loading, setLoading] = useState(true)
  const { user } = useAuthStore()
  const navigate = useNavigate()

  useEffect(() => {
    listParties()
      .then(res => setParties(res.data))
      .finally(() => setLoading(false))
  }, [])

  return (
    <div style={{ maxWidth: 760 }}>
      <div style={{
        background: 'linear-gradient(135deg, #151629 0%, #111827 100%)',
        border: '1px solid rgba(255,255,255,0.09)',
        borderRadius: 8,
        padding: '1.5rem',
        marginBottom: '1.5rem',
      }}>
        <LiveDot />
        <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 34, color: '#fff', marginTop: 12, letterSpacing: 1 }}>
          WatchParty
        </h1>
        <p style={{ color: 'var(--muted)', fontSize: 14 }}>
          Create a live sports room, share an invite code, and chat while everyone watches together.
        </p>
      </div>

      <div style={{ display: 'flex', gap: 10, marginBottom: '1.5rem', flexWrap: 'wrap' }}>
        <Btn onClick={() => navigate('/watchparty/create')}>Create Party</Btn>
        <Btn variant="ghost" onClick={() => navigate('/watchparty/join')}>Join with Code</Btn>
      </div>

      <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: '0.75rem' }}>
        Your parties
      </div>

      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: '3rem' }}><Spinner /></div>
      ) : parties.length === 0 ? (
        <Card style={{ textAlign: 'center', padding: '2.5rem' }}>
          <div style={{ fontSize: 32, marginBottom: 8 }}>🏟️</div>
          <p style={{ color: 'var(--muted)', fontSize: 14 }}>No parties yet. Create one and invite your crew.</p>
        </Card>
      ) : (
        parties.map(party => (
          <Card key={party.id} hover onClick={() => navigate(`/watchparty/${party.id}`)} style={{ marginBottom: 10 }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 12, marginBottom: 8 }}>
              <div>
                <span style={{ fontSize: 16 }}>{SPORT_ICONS[party.sport] || '🏆'} </span>
                <span style={{ fontFamily: 'var(--font-display)', fontSize: 24, fontWeight: 600 }}>{party.name}</span>
              </div>
              <PlatformBadge platform={party.platform} />
            </div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 12, fontSize: 12, color: 'var(--muted)' }}>
              <span>{party.members.length} member{party.members.length !== 1 ? 's' : ''}</span>
              <span style={{ textTransform: 'capitalize' }}>{party.sport}</span>
              <div style={{ display: 'flex', marginLeft: 'auto' }}>
                {party.members.slice(0, 4).map((member, index) => (
                  <div key={member.id} style={{ marginLeft: index > 0 ? -7 : 0, zIndex: 4 - index, border: '1.5px solid var(--card)', borderRadius: '50%' }}>
                    <Avatar name={member.name || member.username || user?.username} color={member.avatar_color} size={22} />
                  </div>
                ))}
              </div>
            </div>
          </Card>
        ))
      )}
    </div>
  )
}
