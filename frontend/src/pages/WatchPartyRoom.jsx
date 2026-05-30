import { useEffect, useRef, useState } from 'react'
import { useNavigate, useParams } from 'react-router-dom'
import { deleteParty, getMessages, getParty, sendMessage } from '../api/client'
import useAuthStore from '../hooks/useAuth'
import { Avatar, Btn, Card, LiveDot, PlatformBadge, Spinner, Toast } from '../components/WatchPartyUI'

const PLATFORM_URLS = {
  youtube: 'https://tv.youtube.com',
  roku: 'https://therokuchannel.roku.com',
  prime: 'https://www.amazon.com/primevideo',
}

const PLATFORM_LABELS = {
  youtube: 'YouTube TV',
  roku: 'Roku TV',
  prime: 'Prime Video',
}

// Function: WatchPartyRoom
export default function WatchPartyRoom() {
  const { id } = useParams()
  const navigate = useNavigate()
  const { user } = useAuthStore()
  const [party, setParty] = useState(null)
  const [messages, setMessages] = useState([])
  const [chatInput, setChatInput] = useState('')
  const [loading, setLoading] = useState(true)
  const [sending, setSending] = useState(false)
  const [toast, setToast] = useState('')
  const [sharing, setSharing] = useState(false)
  const [remoteActive, setRemoteActive] = useState(false)
  const [screenStatus, setScreenStatus] = useState('idle')
  const [watchState, setWatchState] = useState({ playing: false, timestamp: '00:00:00', updatedAt: null, hostName: '' })
  const [timestampInput, setTimestampInput] = useState('00:00:00')
  const chatRef = useRef(null)
  const wsRef = useRef(null)
  const peersRef = useRef(new Map())
  const localStreamRef = useRef(null)
  const micStreamRef = useRef(null)
  const localVideoRef = useRef(null)
  const remoteVideoRef = useRef(null)
  const peerIdsRef = useRef([])
  const sharingRef = useRef(false)
  const watchStateRef = useRef(watchState)

  // Function: showToast
  const showToast = (message) => {
    setToast(message)
    setTimeout(() => setToast(''), 2500)
  }

  useEffect(() => {
    Promise.all([getParty(id), getMessages(id)])
      .then(([partyRes, messageRes]) => {
        setParty(partyRes.data)
        setMessages(messageRes.data)
      })
      .finally(() => setLoading(false))

    const poll = setInterval(() => {
      getMessages(id).then(res => setMessages(res.data)).catch(() => {})
    }, 5000)

    return () => clearInterval(poll)
  }, [id])

  useEffect(() => {
    if (!party || !user) return undefined

    const token = localStorage.getItem('token')
    if (!token) return undefined

    const wsProtocol = window.location.protocol === 'https:' ? 'wss:' : 'ws:'
    const backendHost = window.location.port === '5173' ? `${window.location.hostname}:8000` : window.location.host
    const ws = new WebSocket(`${wsProtocol}//${backendHost}/api/parties/${id}/screen?token=${encodeURIComponent(token)}`)
    wsRef.current = ws

    ws.onmessage = async (event) => {
      const data = JSON.parse(event.data)
      if (data.type === 'peer-list') {
        const peers = data.peers || []
        peerIdsRef.current = peers
        if (sharingRef.current && user.id === party.owner_id) {
          await createOffersForPeers(peers)
        }
        return
      }
      if (data.type === 'peer-joined') {
        peerIdsRef.current = [...new Set([...peerIdsRef.current, data.peerId])]
        if (sharingRef.current && user.id === party.owner_id) {
          await createOfferForPeer(data.peerId)
        }
        if (user.id === party.owner_id && watchStateRef.current.updatedAt) {
          sendSignal({ type: 'watch-sync', ...watchStateRef.current })
        }
        return
      }
      if (data.type === 'peer-left') {
        closePeer(data.peerId)
        peerIdsRef.current = peerIdsRef.current.filter(peerId => peerId !== data.peerId)
        return
      }
      if (data.type === 'screen-started') {
        setScreenStatus(data.from === user.id ? 'sharing' : 'host-sharing')
        return
      }
      if (data.type === 'screen-ended') {
        if (data.from !== user.id) {
          setRemoteActive(false)
          if (remoteVideoRef.current) remoteVideoRef.current.srcObject = null
          setScreenStatus('idle')
        }
        closePeer(data.from)
        return
      }
      if (data.type === 'watch-sync') {
        setWatchState({
          playing: !!data.playing,
          timestamp: data.timestamp || '00:00:00',
          updatedAt: data.updatedAt || new Date().toISOString(),
          hostName: data.hostName || 'Host',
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
      if (data.type === 'answer' && data.sdp) {
        const pc = peersRef.current.get(data.from)
        if (pc) await pc.setRemoteDescription(new RTCSessionDescription(data.sdp))
        return
      }
      if (data.type === 'ice' && data.candidate) {
        const pc = getPeer(data.from)
        await pc.addIceCandidate(new RTCIceCandidate(data.candidate)).catch(() => {})
      }
    }

    ws.onclose = () => setScreenStatus(prev => prev === 'sharing' ? prev : 'idle')

    return () => {
      ws.close()
      stopShare(false)
      closeAllPeers()
    }
  }, [party, user, id])

  useEffect(() => {
    if (chatRef.current) chatRef.current.scrollTop = chatRef.current.scrollHeight
  }, [messages])

  useEffect(() => {
    watchStateRef.current = watchState
  }, [watchState])

  // Function: send
  const send = async () => {
    if (!chatInput.trim() || sending) return
    setSending(true)
    try {
      const res = await sendMessage(id, chatInput.trim())
      setMessages(prev => [...prev, res.data])
      setChatInput('')
    } catch {
      showToast('Failed to send')
    } finally {
      setSending(false)
    }
  }

  // Function: handleDelete
  const handleDelete = async () => {
    if (!window.confirm('Delete this party?')) return
    await deleteParty(id)
    navigate('/watchparty')
  }

  // Function: copyCode
  const copyCode = () => {
    navigator.clipboard.writeText(party.invite_code).catch(() => {})
    showToast('Invite code copied')
  }

  // Function: getInviteLink
  const getInviteLink = () => {
    const url = new URL('/watchparty/view', window.location.origin)
    url.searchParams.set('code', party.invite_code)
    return url.toString()
  }

  // Function: copyInviteLink
  const copyInviteLink = async () => {
    await navigator.clipboard.writeText(getInviteLink()).catch(() => {})
    showToast('Invite link copied')
  }

  // Function: shareInviteLink
  const shareInviteLink = async () => {
    const inviteLink = getInviteLink()
    const shareData = {
      title: `${party.name} WatchParty`,
      text: `Watch my ${party.name} stream with code ${party.invite_code}.`,
      url: inviteLink,
    }

    if (navigator.share) {
      try {
        await navigator.share(shareData)
        return
      } catch {
        return
      }
    }

    await navigator.clipboard.writeText(inviteLink).catch(() => {})
    showToast('Invite link copied')
  }

  // Function: formatTime
  const formatTime = (ts) => {
    const date = new Date(ts)
    return date.toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
  }

  // Function: broadcastWatchSync
  const broadcastWatchSync = (playing) => {
    const nextState = {
      playing,
      timestamp: timestampInput || '00:00:00',
      updatedAt: new Date().toISOString(),
      hostName: user?.username || 'Host',
    }
    setWatchState(nextState)
    sendSignal({ type: 'watch-sync', ...nextState })
    showToast(playing ? 'Watch status set to playing' : 'Watch status paused')
  }

  // Function: sendSignal
  const sendSignal = (message) => {
    if (wsRef.current?.readyState === WebSocket.OPEN) {
      wsRef.current.send(JSON.stringify(message))
    }
  }

  // Function: waitForScreenSocketOpen
  const waitForScreenSocketOpen = () => new Promise(resolve => {
    const ws = wsRef.current
    if (!ws) {
      resolve(false)
      return
    }
    if (ws.readyState === WebSocket.OPEN) {
      resolve(true)
      return
    }
    if (ws.readyState === WebSocket.CLOSING || ws.readyState === WebSocket.CLOSED) {
      resolve(false)
      return
    }

    const timeout = window.setTimeout(() => {
      cleanup()
      resolve(false)
    }, 4000)

    const handleOpen = () => {
      cleanup()
      resolve(true)
    }
    const handleClose = () => {
      cleanup()
      resolve(false)
    }
    const cleanup = () => {
      window.clearTimeout(timeout)
      ws.removeEventListener('open', handleOpen)
      ws.removeEventListener('close', handleClose)
      ws.removeEventListener('error', handleClose)
    }

    ws.addEventListener('open', handleOpen)
    ws.addEventListener('close', handleClose)
    ws.addEventListener('error', handleClose)
  })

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

    if (localStreamRef.current) {
      localStreamRef.current.getTracks().forEach(track => pc.addTrack(track, localStreamRef.current))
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

  // Function: createOfferForPeer
  const createOfferForPeer = async (peerId) => {
    const existingPeer = peersRef.current.get(peerId)
    if (existingPeer && existingPeer.signalingState !== 'stable') {
      closePeer(peerId)
    }

    const pc = getPeer(peerId)
    const offer = await pc.createOffer()
    await pc.setLocalDescription(offer)
    sendSignal({ type: 'offer', target: peerId, sdp: pc.localDescription })
  }

  // Function: createOffersForPeers
  const createOffersForPeers = async (peerIds) => {
    const uniquePeerIds = [...new Set(peerIds)].filter(peerId => peerId !== user?.id)
    await Promise.all(uniquePeerIds.map(peerId => createOfferForPeer(peerId)))
  }

  // Function: startShare
  const startShare = async () => {
    try {
      const stream = await navigator.mediaDevices.getDisplayMedia({
        video: true,
        audio: {
          echoCancellation: false,
          noiseSuppression: false,
          autoGainControl: false,
        },
      })
      const micStream = await navigator.mediaDevices.getUserMedia({ audio: true }).catch(() => null)
      const mixedStream = new MediaStream([
        ...stream.getVideoTracks(),
        ...stream.getAudioTracks(),
        ...(micStream ? micStream.getAudioTracks() : []),
      ])
      localStreamRef.current = mixedStream
      micStreamRef.current = micStream
      sharingRef.current = true
      setSharing(true)
      setScreenStatus('sharing')
      if (localVideoRef.current) localVideoRef.current.srcObject = mixedStream
      stream.getVideoTracks()[0].onended = () => stopShare()
      if (stream.getAudioTracks().length === 0 && !micStream) {
        showToast('No audio was captured. Share a browser tab and enable audio.')
      } else if (stream.getAudioTracks().length === 0) {
        showToast('Mic audio is sharing. For game audio, share a tab and enable audio.')
      }
      const socketReady = await waitForScreenSocketOpen()
      if (!socketReady) {
        stopShare(false)
        showToast('Screen share is ready, but the room connection is still loading. Try again.')
        return
      }
      sendSignal({ type: 'screen-started' })
      await createOffersForPeers(peerIdsRef.current)
    } catch (err) {
      stopShare(false)
      showToast('Screen share was not started')
    }
  }

  // Function: stopShare
  const stopShare = (broadcast = true) => {
    localStreamRef.current?.getTracks().forEach(track => track.stop())
    micStreamRef.current?.getTracks().forEach(track => track.stop())
    localStreamRef.current = null
    micStreamRef.current = null
    sharingRef.current = false
    setSharing(false)
    setScreenStatus('idle')
    if (localVideoRef.current) localVideoRef.current.srcObject = null
    closeAllPeers()
    if (broadcast) sendSignal({ type: 'screen-ended' })
  }

  if (loading) {
    return <div style={{ display: 'flex', justifyContent: 'center', padding: '4rem' }}><Spinner /></div>
  }

  if (!party) {
    return <div style={{ color: 'var(--muted)' }}>Party not found.</div>
  }

  const isOwner = user?.id === party.owner_id
  const memberStrip = (
    <div className="watchparty-member-strip" aria-label="Party members">
      {party.members.map(member => (
        <div key={member.id} className="watchparty-member-chip" title={member.name || member.username}>
          <Avatar name={member.name || member.username} color={member.avatar_color} size={22} />
          <span className="watchparty-member-name">{member.name || member.username}</span>
          {member.id === party.owner_id && <span style={{ fontSize: 10, color: 'var(--accent)' }}>host</span>}
        </div>
      ))}
    </div>
  )

  const chatPanel = (
    <Card style={{ padding: 0, overflow: 'hidden' }}>
      <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, padding: '0.85rem 1rem', borderBottom: '1px solid rgba(255,255,255,0.09)' }}>
        <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.08em' }}>Group chat</div>
        <span style={{ color: 'var(--muted)', fontSize: 12 }}>{messages.length}</span>
      </div>
      <div ref={chatRef} className="watchparty-chat-list">
        {messages.length === 0 && <p style={{ color: 'var(--muted)', fontSize: 13, textAlign: 'center', margin: 'auto' }}>No messages yet. Say something.</p>}
        {messages.map(message => (
          <div key={message.id} style={{ display: 'flex', gap: 8, alignItems: 'flex-start' }}>
            <Avatar name={message.user.name || message.user.username} color={message.user.avatar_color} size={26} />
            <div style={{ minWidth: 0 }}>
              <div style={{ display: 'flex', gap: 6, alignItems: 'baseline', marginBottom: 2, flexWrap: 'wrap' }}>
                <span style={{ fontSize: 12, fontWeight: 700, color: message.user.id === user?.id ? 'var(--danger)' : 'var(--text)' }}>{message.user.name || message.user.username}</span>
                <span style={{ fontSize: 10, color: 'var(--muted)' }}>{formatTime(message.created_at)}</span>
              </div>
              <div style={{ fontSize: 13, color: 'var(--text)', lineHeight: 1.5, overflowWrap: 'anywhere' }}>{message.content}</div>
            </div>
          </div>
        ))}
      </div>
      <div style={{ borderTop: '1px solid rgba(255,255,255,0.09)', display: 'flex', gap: 0 }}>
        <input
          value={chatInput}
          onChange={e => setChatInput(e.target.value)}
          onKeyDown={e => e.key === 'Enter' && send()}
          placeholder="Say something..."
          style={{ flex: 1, minWidth: 0, background: 'transparent', border: 'none', padding: '12px 14px', color: 'var(--text)', fontSize: 13, outline: 'none' }}
        />
        <button onClick={send} disabled={sending || !chatInput.trim()} style={{
          background: 'var(--danger)',
          border: 'none',
          padding: '0 18px',
          color: '#fff',
          fontSize: 16,
          cursor: 'pointer',
          opacity: (!chatInput.trim() || sending) ? 0.4 : 1,
        }}>
          Send
        </button>
      </div>
    </Card>
  )

  return (
    <div className="watchparty-room">
      <div className="watchparty-topbar">
        <button onClick={() => navigate('/watchparty')} style={{ background: 'none', border: 'none', color: 'var(--muted)', fontSize: 14 }}>
          Back to WatchParty
        </button>
        {isOwner && (
          <Btn variant="ghost" style={{ padding: '6px 10px', fontSize: 12, color: 'var(--danger)', borderColor: 'rgba(248,81,73,0.3)' }} onClick={handleDelete}>
            Delete
          </Btn>
        )}
      </div>

      <div className="watchparty-theater">
        <div className="watchparty-stage">
          <div style={{ background: 'linear-gradient(135deg, #151629, #111827)', border: '1px solid rgba(255,255,255,0.09)', borderRadius: 8, padding: '1rem', marginBottom: '1rem' }}>
            <div style={{ display: 'flex', alignItems: 'flex-start', justifyContent: 'space-between', gap: 14, marginBottom: 12, flexWrap: 'wrap' }}>
              <div style={{ minWidth: 0 }}>
                <div style={{ display: 'flex', alignItems: 'center', gap: 10, marginBottom: 8, flexWrap: 'wrap' }}>
                  <LiveDot />
                  <PlatformBadge platform={party.platform} />
                  <span style={{ color: 'var(--muted)', fontSize: 12 }}>{party.members.length} members · {party.sport}</span>
                </div>
                <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 34, lineHeight: 1, fontWeight: 700, color: '#fff', marginBottom: 4 }}>{party.name}</h1>
              </div>
              <div style={{ display: 'flex', alignItems: 'center', gap: 8, flexWrap: 'wrap', justifyContent: 'flex-end' }}>
                <div style={{ fontFamily: 'monospace', fontSize: 16, fontWeight: 700, letterSpacing: '0.1em', color: 'var(--text)', background: 'rgba(255,255,255,0.06)', border: '1px solid rgba(255,255,255,0.09)', borderRadius: 8, padding: '6px 10px' }}>{party.invite_code}</div>
                <Btn variant="ghost" onClick={copyCode} style={{ padding: '7px 12px', fontSize: 12 }}>Copy Code</Btn>
                {isOwner && (
                  <>
                    <Btn onClick={copyInviteLink} style={{ padding: '7px 12px', fontSize: 12 }}>Copy Invite Link</Btn>
                    <Btn variant="ghost" onClick={shareInviteLink} style={{ padding: '7px 12px', fontSize: 12 }}>Share</Btn>
                  </>
                )}
              </div>
            </div>
            {memberStrip}
          </div>

          <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 10 }}>Host screen</div>
          <Card style={{ marginBottom: '1rem', padding: 0, overflow: 'hidden' }}>
            <div className="watchparty-screen">
              {isOwner ? (
                <video ref={localVideoRef} autoPlay muted playsInline style={{ width: '100%', height: '100%', objectFit: 'contain', display: sharing ? 'block' : 'none' }} />
              ) : (
                <video ref={remoteVideoRef} autoPlay playsInline controls style={{ width: '100%', height: '100%', objectFit: 'contain', display: remoteActive ? 'block' : 'none' }} />
              )}
              {((isOwner && !sharing) || (!isOwner && !remoteActive)) && (
                <div style={{ textAlign: 'center', padding: 24 }}>
                  <div style={{ fontFamily: 'var(--font-display)', fontSize: 30, marginBottom: 6 }}>
                    {isOwner ? 'Share your screen' : 'Waiting for host'}
                  </div>
                  <p style={{ color: 'var(--muted)', fontSize: 13, maxWidth: 420 }}>
                    {isOwner
                      ? 'Share a tab, window, or screen with the party. Protected streaming video may appear black.'
                      : 'The host can start sharing a tab, window, or screen from this room.'}
                  </p>
                </div>
              )}
            </div>
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 12, padding: '0.85rem 1rem', flexWrap: 'wrap' }}>
              <span style={{ color: 'var(--muted)', fontSize: 12 }}>
                {screenStatus === 'sharing' ? 'You are sharing' : screenStatus === 'host-sharing' ? 'Host is sharing' : 'No active screen share'}
              </span>
              {isOwner && (
                sharing ? (
                  <Btn variant="ghost" onClick={() => stopShare()} style={{ color: 'var(--danger)', borderColor: 'rgba(248,81,73,0.3)' }}>Stop Sharing</Btn>
                ) : (
                  <Btn onClick={startShare}>Share Screen</Btn>
                )
              )}
            </div>
          </Card>

          <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(260px, 1fr))', gap: 12, marginBottom: '1rem' }}>
            <Card>
              <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 10 }}>Watch sync</div>
              <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', gap: 14, flexWrap: 'wrap' }}>
                <div>
                  <div style={{ fontFamily: 'var(--font-display)', fontSize: 26, lineHeight: 1 }}>
                    {watchState.playing ? 'Playing' : 'Paused'} at {watchState.timestamp}
                  </div>
                  <p style={{ color: 'var(--muted)', fontSize: 13, marginTop: 4 }}>
                    {watchState.updatedAt
                      ? `${watchState.hostName || 'Host'} updated this at ${formatTime(watchState.updatedAt)}`
                      : 'Open your streaming app, then match the host timestamp.'}
                  </p>
                </div>
                <a href={PLATFORM_URLS[party.platform]} target="_blank" rel="noopener noreferrer" style={{
                  padding: '8px 12px',
                  border: '1px solid rgba(255,255,255,0.14)',
                  borderRadius: 8,
                  color: 'var(--text)',
                  fontSize: 13,
                }}>
                  Open {PLATFORM_LABELS[party.platform]}
                </a>
              </div>

              {isOwner && (
                <div style={{ display: 'flex', gap: 10, marginTop: 14, flexWrap: 'wrap' }}>
                  <input
                    value={timestampInput}
                    onChange={event => setTimestampInput(event.target.value)}
                    placeholder="00:00:00"
                    style={{
                      width: 120,
                      background: 'var(--surface)',
                      border: '1px solid rgba(255,255,255,0.12)',
                      borderRadius: 8,
                      padding: '9px 10px',
                      color: 'var(--text)',
                      fontFamily: 'monospace',
                      fontSize: 14,
                    }}
                  />
                  <Btn onClick={() => broadcastWatchSync(true)}>Sync Play</Btn>
                  <Btn variant="ghost" onClick={() => broadcastWatchSync(false)}>Sync Pause</Btn>
                </div>
              )}
            </Card>

            <Card>
              <div style={{ fontSize: 11, fontWeight: 700, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 10 }}>Watch on</div>
              <div style={{ display: 'grid', gridTemplateColumns: 'repeat(auto-fit, minmax(110px, 1fr))', gap: 8 }}>
                {['youtube', 'roku', 'prime'].map(platform => {
                  const isActive = party.platform === platform
                  const colors = { youtube: '#ff5656', roku: '#58a6ff', prime: '#f0b45b' }
                  const icons = { youtube: 'TV', roku: 'Roku', prime: 'Prime' }
                  return (
                    <a key={platform} href={PLATFORM_URLS[platform]} target="_blank" rel="noopener noreferrer" style={{
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      minHeight: 44,
                      padding: '8px 10px',
                      background: isActive ? 'rgba(255,255,255,0.04)' : 'var(--surface)',
                      border: `1px solid ${isActive ? colors[platform] : 'rgba(255,255,255,0.09)'}`,
                      borderRadius: 8,
                      color: isActive ? colors[platform] : 'var(--muted)',
                      fontSize: 12,
                      fontWeight: 700,
                      textAlign: 'center',
                    }}>
                      {icons[platform]}
                    </a>
                  )
                })}
              </div>
            </Card>
          </div>
        </div>

        <aside className="watchparty-chat-rail">
          {chatPanel}
        </aside>
      </div>

      <Toast message={toast} />
    </div>
  )
}
