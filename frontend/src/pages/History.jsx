import { useState, useEffect } from 'react'
import { getHistory, deletePrediction } from '../api/client'
import toast from 'react-hot-toast'

// Function: History
export default function History() {
  const [data, setData]     = useState({ predictions: [], total: 0, page: 1, per_page: 10 })
  const [page, setPage]     = useState(1)
  const [loading, setLoading] = useState(true)

  // Function: fetchHistory
  const fetchHistory = async (p) => {
    setLoading(true)
    try {
      const res = await getHistory(p, 10)
      setData(res.data)
    } catch {
      toast.error('Failed to load history')
    } finally {
      setLoading(false)
    }
  }

  useEffect(() => { fetchHistory(page) }, [page])

  // Function: handleDelete
  const handleDelete = async (id) => {
    try {
      await deletePrediction(id)
      toast.success('Deleted')
      fetchHistory(page)
    } catch {
      toast.error('Delete failed')
    }
  }

  const totalPages = Math.ceil(data.total / data.per_page)

  // Function: confColor
  const confColor = (c) =>
    c === 'High' ? 'var(--success)' : c === 'Medium' ? 'var(--accent)' : 'var(--muted)'

  return (
    <div className="fade-up">
      <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 42, letterSpacing: 2, color: 'var(--accent)', marginBottom: '0.25rem' }}>
        HISTORY
      </h1>
      <p style={{ color: 'var(--muted)', fontSize: 14, marginBottom: '2rem' }}>
        {data.total} total prediction{data.total !== 1 ? 's' : ''}
      </p>

      {loading ? (
        <div style={{ color: 'var(--muted)', fontSize: 14 }}>Loading...</div>
      ) : data.predictions.length === 0 ? (
        <div style={{
          background: 'var(--card)', border: '1px solid var(--border)',
          borderRadius: 10, padding: '3rem', textAlign: 'center', color: 'var(--muted)'
        }}>
          No predictions yet. Go make one!
        </div>
      ) : (
        <>
          <div style={{ display: 'flex', flexDirection: 'column', gap: 10 }}>
            {data.predictions.map(p => (
              <div key={p.id} style={{
                background: 'var(--card)', border: '1px solid var(--border)',
                borderRadius: 10, padding: '1rem 1.25rem',
                display: 'grid', gridTemplateColumns: '1fr 1fr 100px 90px 90px 40px',
                alignItems: 'center', gap: 12,
              }}>
                {/* Teams */}
                <div>
                  <div style={{ fontSize: 14, fontWeight: 500 }}>{p.home_team}</div>
                  <div style={{ fontSize: 12, color: 'var(--muted)' }}>vs {p.away_team}</div>
                </div>

                {/* Winner */}
                <div>
                  <div style={{ fontSize: 13, fontWeight: 600, color: 'var(--accent)' }}>
                    {p.predicted_winner}
                  </div>
                  <div style={{ fontSize: 11, color: 'var(--muted)' }}>predicted winner</div>
                </div>

                {/* Probability bar */}
                <div>
                  <div style={{ fontSize: 11, color: 'var(--muted)', marginBottom: 4 }}>
                    {Math.round(p.home_win_probability * 100)}% home
                  </div>
                  <div style={{ height: 6, background: 'var(--border)', borderRadius: 3, overflow: 'hidden' }}>
                    <div style={{
                      height: '100%', width: `${Math.round(p.home_win_probability * 100)}%`,
                      background: 'var(--accent)', borderRadius: 3
                    }} />
                  </div>
                </div>

                {/* Confidence */}
                <div style={{ fontSize: 12, fontWeight: 600, color: confColor(p.confidence) }}>
                  {p.confidence}
                </div>

                {/* Date */}
                <div style={{ fontSize: 11, color: 'var(--muted)' }}>
                  {new Date(p.created_at).toLocaleDateString()}
                </div>

                {/* Delete */}
                <button onClick={() => handleDelete(p.id)} style={{
                  background: 'transparent', border: '1px solid var(--border)',
                  borderRadius: 6, padding: '4px 8px', color: 'var(--muted)',
                  fontSize: 16, lineHeight: 1,
                }}
                onMouseEnter={e => { e.target.style.borderColor = 'var(--danger)'; e.target.style.color = 'var(--danger)' }}
                onMouseLeave={e => { e.target.style.borderColor = 'var(--border)'; e.target.style.color = 'var(--muted)' }}>
                  ×
                </button>
              </div>
            ))}
          </div>

          {/* Pagination */}
          {totalPages > 1 && (
            <div style={{ display: 'flex', gap: 8, marginTop: '1.5rem', justifyContent: 'center' }}>
              <button onClick={() => setPage(p => Math.max(1, p-1))} disabled={page === 1}
                style={pageBtn(page === 1)}>← Prev</button>
              <span style={{ padding: '8px 16px', fontSize: 13, color: 'var(--muted)' }}>
                {page} / {totalPages}
              </span>
              <button onClick={() => setPage(p => Math.min(totalPages, p+1))} disabled={page === totalPages}
                style={pageBtn(page === totalPages)}>Next →</button>
            </div>
          )}
        </>
      )}
    </div>
  )
}

// Function: pageBtn
const pageBtn = (disabled) => ({
  padding: '8px 16px', fontSize: 13,
  background: 'var(--card)', border: '1px solid var(--border)',
  borderRadius: 6, color: disabled ? 'var(--muted)' : 'var(--text)',
  cursor: disabled ? 'not-allowed' : 'pointer',
})
