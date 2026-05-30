import { useEffect, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router-dom'
import { getErrorMessage, getInviteParty, joinParty } from '../api/client'
import { Btn, Card, PlatformBadge, Spinner, Toast } from '../components/WatchPartyUI'
import useAuthStore from '../hooks/useAuth'

// Function: WatchPartyViewer
export default function WatchPartyViewer() {
  const [searchParams] = useSearchParams()
  const navigate = useNavigate()
  const inviteCode = (searchParams.get('code') || '').toUpperCase()
  const { user, token, logout } = useAuthStore()
  const [party, setParty] = useState(null)
  const [loading, setLoading] = useState(true)
  const [joining, setJoining] = useState(false)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')

  const viewerPath = `/watchparty/view?code=${encodeURIComponent(inviteCode)}`
  const loginPath = `/login?redirect=${encodeURIComponent(viewerPath)}`
  const registerPath = `/register?redirect=${encodeURIComponent(viewerPath)}`
  const isSignedIn = !!user && !!token
  const isHostAccount = isSignedIn && party?.owner_id === user.id

  // Function: showToast
  const showToast = (message) => {
    setToast(message)
    setTimeout(() => setToast(''), 2500)
  }

  useEffect(() => {
    if (!inviteCode) {
      setError('Invite code is missing')
      setLoading(false)
      return
    }

    getInviteParty(inviteCode)
      .then(res => setParty(res.data))
      .catch(err => setError(getErrorMessage(err, 'Invalid invite link')))
      .finally(() => setLoading(false))
  }, [inviteCode])

  // Function: handleJoin
  const handleJoin = async () => {
    if (!isSignedIn) {
      showToast('Sign in or create an account before joining')
      return
    }

    if (isHostAccount) {
      navigate(`/watchparty/${party.id}`)
      return
    }

    setJoining(true)
    try {
      const res = await joinParty(inviteCode)
      navigate(`/watchparty/${res.data.id}`)
    } catch (err) {
      showToast(getErrorMessage(err, 'Could not join this party'))
      setJoining(false)
    }
  }

  // Function: handleUseAnotherAccount
  const handleUseAnotherAccount = () => {
    logout()
    showToast('Signed out. Choose an account for this invite.')
  }

  if (loading) {
    return (
      <main style={{ minHeight: '100vh', display: 'grid', placeItems: 'center', background: 'var(--bg)' }}>
        <Spinner />
      </main>
    )
  }

  if (error) {
    return (
      <main style={{ minHeight: '100vh', background: 'var(--bg)', color: 'var(--text)', padding: '2rem' }}>
        <div style={{ maxWidth: 460, margin: '10vh auto 0' }}>
          <Card>
            <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 34, marginBottom: 6 }}>Invite unavailable</h1>
            <p style={{ color: 'var(--muted)', marginBottom: 18 }}>{error}</p>
            <Link to="/login" style={{ color: 'var(--accent2)', fontSize: 14 }}>Sign in instead</Link>
          </Card>
        </div>
      </main>
    )
  }

  return (
    <main style={{ minHeight: '100vh', background: 'var(--bg)', color: 'var(--text)', padding: 'clamp(1rem, 4vw, 2.5rem)' }}>
      <div style={{ width: 'min(100%, 760px)', margin: '8vh auto 0' }}>
        <Card>
          <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 16, flexWrap: 'wrap', marginBottom: 18 }}>
            <div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, flexWrap: 'wrap' }}>
                <PlatformBadge platform={party.platform} />
                <span style={{ color: 'var(--muted)', fontSize: 12 }}>Hosted by {party.host_name}</span>
              </div>
              <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 40, lineHeight: 1, marginBottom: 6 }}>{party.name}</h1>
              <p style={{ color: 'var(--muted)', fontSize: 14 }}>
                Join with a viewer account to view the host screen, send chat messages, and sync with the party.
              </p>
              {isHostAccount && (
                <p style={{ color: 'var(--danger)', fontSize: 13, marginTop: 8 }}>
                  You are signed in as the host in this browser. Use another account to test the viewer invite.
                </p>
              )}
            </div>
            <div style={{ color: 'var(--muted)', fontSize: 12, fontFamily: 'monospace', letterSpacing: '0.08em', border: '1px solid rgba(255,255,255,0.12)', borderRadius: 8, padding: '6px 10px' }}>
              {party.invite_code}
            </div>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: 10, flexWrap: 'wrap' }}>
            <Btn onClick={handleJoin} loading={joining}>
              {isHostAccount ? 'Open Host Room' : 'Join Party'}
            </Btn>
            {!isSignedIn && (
              <>
                <Link to={loginPath} style={secondaryLinkStyle}>Sign in</Link>
                <Link to={registerPath} style={secondaryLinkStyle}>Sign up</Link>
              </>
            )}
            {isSignedIn && (
              <span style={{ color: 'var(--muted)', fontSize: 13 }}>
                Joining as {user.username}
              </span>
            )}
            {isSignedIn && (
              <button type="button" onClick={handleUseAnotherAccount} style={linkButtonStyle}>
                Use another account
              </button>
            )}
          </div>
        </Card>
      </div>
      <Toast message={toast} />
    </main>
  )
}

const secondaryLinkStyle = {
  padding: '8px 12px',
  border: '1px solid rgba(255,255,255,0.14)',
  borderRadius: 8,
  color: 'var(--text)',
  fontSize: 13,
}

const linkButtonStyle = {
  background: 'none',
  border: 'none',
  color: 'var(--accent2)',
  fontSize: 13,
  padding: '8px 4px',
}
