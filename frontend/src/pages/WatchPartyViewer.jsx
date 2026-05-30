import { useEffect, useRef, useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { getErrorMessage, getInviteParty } from '../api/client'
import { Card, PlatformBadge, Spinner, Toast } from '../components/WatchPartyUI'

// Function: WatchPartyViewer
export default function WatchPartyViewer() {
  const [searchParams] = useSearchParams()
  const inviteCode = (searchParams.get('code') || '').toUpperCase()
  const [party, setParty] = useState(null)
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState('')
  const [toast, setToast] = useState('')
  const [remoteActive, setRemoteActive] = useState(false)
  const [screenStatus, setScreenStatus] = useState('idle')
  const [watchState, setWatchState] = useState({ playing: false, timestamp: '00:00:00', updatedAt: null, hostName: '' })
  const wsRef = useRef(null)
  const peersRef = useRef(new Map())
  const remoteVideoRef = useRef(null)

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

  useEffect(() => {
    if (!party) return undefined

    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const backendHost = window.location.port === '5173' ? `${window.location.hostname}:8000` : window.location.host
    const ws = new WebSocket(`${wsProtocol}//${backendHost}/api/parties/invite/${encodeURIComponent(inviteCode)}/screen`)
    wsRef.current = ws

    ws.onmessage = async (event) => {
      const data = JSON.parse(event.data)

      if (data.type === 'screen-started') {
        setScreenStatus('host-sharing')
        return
      }
      if (data.type === 'screen-ended') {
        setRemoteActive(false)
        if (remoteVideoRef.current) remoteVideoRef.current.srcObject = null
        setScreenStatus('idle')
        closePeer(data.from)
        return
      }
      if (data.type === 'watch-sync') {
        setWatchState({
          playing: !!data.playing,
          timestamp: data.timestamp || '00:00:00',
          updatedAt: data.updatedAt || new Date().toISOString(),
          hostName: data.hostName || party.host_name || 'Host',
        })
        return
      }
      if (data.type === 'offer' && data.sdp) {
        const pc = getPeer(data.from)
        await pc.setRemoteDescription(new RTCSessionDescription(data.sdp))
        const answer = await pc.createAnswer()
        await pc.setLocalDescription(answer)
        sendSignal({ type: 'answer', target: data.from, sdp: pc.localDescription })
        return
      }
      if (data.type === 'ice' && data.candidate) {
        const pc = getPeer(data.from)
        await pc.addIceCandidate(new RTCIceCandidate(data.candidate)).catch(() => {})
      }
    }

    ws.onclose = () => setScreenStatus(prev => prev === 'host-sharing' ? prev : 'idle')

    return () => {
      ws.close()
      closeAllPeers()
    }
  }, [party, inviteCode])

  // Function: sendSignal
  const sendSignal = (message) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message))
    }
  }

  // Function: getPeer
  const getPeer = (peerId) => {
    if (peersRef.current.has(peerId)) return peersRef.current.get(peerId)

    const pc = new RTCPeerConnection({
      iceServers: [{ urls: 'stun:stun.l.google.com:19302' }],
    })

    pc.onicecandidate = (event) => {
      if (event.candidate) {
        sendSignal({ type: 'ice', target: peerId, candidate: event.candidate })
      }
    }

    pc.ontrack = (event) => {
      if (remoteVideoRef.current && event.streams[0]) {
        remoteVideoRef.current.srcObject = event.streams[0]
        remoteVideoRef.current.muted = false
        remoteVideoRef.current.volume = 1
        remoteVideoRef.current.play().catch(() => {
          showToast('Press play or unmute the shared screen to hear audio')
        })
        setRemoteActive(true)
        setScreenStatus('host-sharing')
      }
    }

    peersRef.current.set(peerId, pc)
    return pc
  }

  // Function: closePeer
  const closePeer = (peerId) => {
    const pc = peersRef.current.get(peerId)
    if (pc) pc.close()
    peersRef.current.delete(peerId)
  }

  // Function: closeAllPeers
  const closeAllPeers = () => {
    peersRef.current.forEach(pc => pc.close())
    peersRef.current.clear()
  }

  // Function: formatTime
  const formatTime = (ts) => {
    const date = new Date(ts)
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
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
      <div className="watchparty-room">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', gap: 12, marginBottom: 16, flexWrap: 'wrap' }}>
          <div>
            <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, flexWrap: 'wrap' }}>
              <PlatformBadge platform={party.platform} />
              <span style={{ color: 'var(--muted)', fontSize: 12 }}>Hosted by {party.host_name}</span>
            </div>
            <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 40, lineHeight: 1 }}>{party.name}</h1>
          </div>
          <Link to={`/watchparty/join?code=${encodeURIComponent(inviteCode)}`} style={{
            padding: '8px 12px',
            border: '1px solid rgba(255,255,255,0.14)',
            borderRadius: 8,
            color: 'var(--text)',
            fontSize: 13,
          }}>
            Join with account
          </Link>
        </div>

        <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 10 }}>Host screen</div>
        <Card style={{ marginBottom: '1rem', padding: 0, overflow: 'hidden' }}>
          <div className="watchparty-screen">
            <video ref={remoteVideoRef} autoPlay playsInline controls style={{ width: '100%', height: '100%', objectFit: 'contain', display: remoteActive ? 'block' : 'none' }} />
            {!remoteActive && (
              <div style={{ textAlign: 'center', padding: 24 }}>
                <div style={{ fontFamily: 'var(--font-display)', fontSize: 30, marginBottom: 6 }}>Waiting for host</div>
                <p style={{ color: 'var(--muted)', fontSize: 13, maxWidth: 420 }}>
                  This invite is view-only. The host account stays private while their shared screen appears here.
                </p>
              </div>
            )}
          </div>
          <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, padding: '0.85rem 1rem', flexWrap: 'wrap' }}>
            <span style={{ color: 'var(--muted)', fontSize: 12 }}>
              {screenStatus === 'host-sharing' ? 'Host is sharing' : 'No active screen share'}
            </span>
            <span style={{ color: 'var(--muted)', fontSize: 12, fontFamily: 'monospace', letterSpacing: '0.08em' }}>{party.invite_code}</span>
          </div>
        </Card>

        <Card>
          <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 10 }}>Watch sync</div>
          <div style={{ fontFamily: 'var(--font-display)', fontSize: 26, lineHeight: 1 }}>
            {watchState.playing ? 'Playing' : 'Paused'} at {watchState.timestamp}
          </div>
          <p style={{ color: 'var(--muted)', fontSize: 13, marginTop: 4 }}>
            {watchState.updatedAt
              ? `${watchState.hostName || 'Host'} updated this at ${formatTime(watchState.updatedAt)}`
              : 'The host can share a timestamp from their room.'}
          </p>
        </Card>
      </div>
      <Toast message={toast} />
    </main>
  )
}
