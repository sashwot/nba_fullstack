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
    <div className="watchparty-home">
      <section className="watchparty-home-hero">
        <div>
          <LiveDot />
          <h1>WatchParty</h1>
          <p>
            Host the game, bring your crew, share the screen, and keep the reactions moving in one room.
          </p>
        </div>
        <div className="watchparty-hero-actions">
          <Btn onClick={() => navigate('/watchparty/create')}>Create Party</Btn>
          <Btn variant="ghost" onClick={() => navigate('/watchparty/join')}>Join with Code</Btn>
        </div>
      </section>

      <div className="watchparty-home-metrics">
        <div>
          <span>{parties.length}</span>
          <p>active rooms</p>
        </div>
        <div>
          <span>{parties.reduce((total, party) => total + party.members.length, 0)}</span>
          <p>members</p>
        </div>
        <div>
          <span>{parties.filter(party => party.owner_id === user?.id).length}</span>
          <p>hosted by you</p>
        </div>
      </div>

      <div className="watchparty-section-head">
        <div>
          <span>Your parties</span>
          <p>Jump back into a room or start a new one.</p>
        </div>
      </div>

      {loading ? (
        <div style={{ display: 'flex', justifyContent: 'center', padding: '3rem' }}><Spinner /></div>
      ) : parties.length === 0 ? (
        <Card style={{ textAlign: 'center', padding: '2.5rem', borderStyle: 'dashed' }}>
          <div style={{ fontFamily: 'var(--font-display)', fontSize: 32, marginBottom: 6 }}>No rooms yet</div>
          <p style={{ color: 'var(--muted)', fontSize: 14, marginBottom: 18 }}>Create your first WatchParty and invite your crew.</p>
          <Btn onClick={() => navigate('/watchparty/create')}>Create Party</Btn>
        </Card>
      ) : (
        <div className="watchparty-party-grid">
          {parties.map(party => (
            <Card key={party.id} hover onClick={() => navigate(`/watchparty/${party.id}`)} style={{ padding: 0, overflow: 'hidden' }}>
              <div className="watchparty-party-card">
                <div className="watchparty-party-accent" />
                <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 12, marginBottom: 12 }}>
                  <div>
                    <div style={{ fontSize: 20, marginBottom: 6 }}>{SPORT_ICONS[party.sport] || '🏆'}</div>
                    <div style={{ fontFamily: 'var(--font-display)', fontSize: 28, lineHeight: 1, fontWeight: 600 }}>{party.name}</div>
                  </div>
                  <PlatformBadge platform={party.platform} />
                </div>
                <div className="watchparty-party-meta">
                  <span>{party.members.length} member{party.members.length !== 1 ? 's' : ''}</span>
                  <span>{party.owner_id === user?.id ? 'You host' : 'Joined'}</span>
                  <span style={{ textTransform: 'capitalize' }}>{party.sport}</span>
                </div>
                <div className="watchparty-party-footer">
                  <div style={{ display: 'flex' }}>
                    {party.members.slice(0, 5).map((member, index) => (
                      <div key={member.id} style={{ marginLeft: index > 0 ? -7 : 0, zIndex: 5 - index, border: '1.5px solid var(--card)', borderRadius: '50%' }}>
                        <Avatar name={member.name || member.username || user?.username} color={member.avatar_color} size={24} />
                      </div>
                    ))}
                  </div>
                  <span>Open room</span>
                </div>
              </div>
            </Card>
          ))}
        </div>
      )}
    </div>
  )
}
