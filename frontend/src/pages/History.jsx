import { useEffect, useMemo, useState } from 'react'
import { Link } from 'react-router-dom'
import { deletePrediction, getHistory } from '../api/client'
import toast from 'react-hot-toast'

// Function: History
export default function History() {
  const [data, setData] = useState({ predictions: [], total: 0, page: 1, per_page: 10 })
  const [page, setPage] = useState(1)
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

  const totalPages = Math.ceil(data.total / data.per_page)
  const pageStats = useMemo(() => {
    const highConfidence = data.predictions.filter(p => p.confidence === 'High').length
    const avgConfidence = data.predictions.length
      ? Math.round(data.predictions.reduce((sum, p) => (
        sum + Math.max(p.home_win_probability, p.away_win_probability)
      ), 0) / data.predictions.length * 100)
      : 0

    return { highConfidence, avgConfidence }
  }, [data.predictions])

  // Function: handleDelete
  const handleDelete = async (id) => {
    if (!window.confirm('Delete this prediction?')) return
    try {
      await deletePrediction(id)
      toast.success('Deleted')
      fetchHistory(page)
    } catch {
      toast.error('Delete failed')
    }
  }

  return (
    <div className="fade-up" style={{ maxWidth: 1180 }}>
      <section style={headerStyle}>
        <div>
          <div style={sectionLabel}>Prediction history</div>
          <h1 style={titleStyle}>Your prediction log</h1>
          <p style={subtitleStyle}>{data.total} total prediction{data.total !== 1 ? 's' : ''} saved to history.</p>
        </div>
        <Link to="/predict" style={primaryActionStyle}>New prediction</Link>
      </section>

      <section style={summaryGridStyle}>
        <SummaryCard label="Total saved" value={data.total} />
        <SummaryCard label="This page" value={data.predictions.length} />
        <SummaryCard label="High confidence" value={pageStats.highConfidence} />
        <SummaryCard label="Avg confidence" value={pageStats.avgConfidence ? `${pageStats.avgConfidence}%` : '-'} />
      </section>

      <section style={panelStyle}>
        <div style={panelHeaderStyle}>
          <div>
            <h2 style={panelTitleStyle}>Recent predictions</h2>
            <p style={panelSubtitleStyle}>Matchups, probabilities, confidence, and saved date.</p>
          </div>
          {totalPages > 1 && (
            <span style={{ color: 'var(--muted)', fontSize: 13 }}>Page {page} of {totalPages}</span>
          )}
        </div>

        {loading ? (
          <EmptyState text="Loading history..." />
        ) : data.predictions.length === 0 ? (
          <EmptyState text="No predictions yet. Run one to start your log." action={<Link to="/predict" style={textLinkStyle}>Go to Predict</Link>} />
        ) : (
          <div>
            <div className="history-row history-head" style={historyHeadStyle}>
              <div>Matchup</div>
              <div>Winner</div>
              <div>Probability</div>
              <div>Confidence</div>
              <div>Date</div>
              <div />
            </div>

            <div style={{ display: 'grid', gap: 8 }}>
              {data.predictions.map(prediction => (
                <PredictionRow
                  key={prediction.id}
                  prediction={prediction}
                  onDelete={() => handleDelete(prediction.id)}
                />
              ))}
            </div>
          </div>
        )}
      </section>

      {totalPages > 1 && !loading && (
        <nav style={paginationStyle} aria-label="Prediction history pages">
          <button onClick={() => setPage(p => Math.max(1, p - 1))} disabled={page === 1} style={pageBtn(page === 1)}>Prev</button>
          <span style={{ padding: '8px 16px', fontSize: 13, color: 'var(--muted)' }}>{page} / {totalPages}</span>
          <button onClick={() => setPage(p => Math.min(totalPages, p + 1))} disabled={page === totalPages} style={pageBtn(page === totalPages)}>Next</button>
        </nav>
      )}
    </div>
  )
}

// Function: SummaryCard
function SummaryCard({ label, value }) {
  return (
    <article style={summaryCardStyle}>
      <div style={summaryLabelStyle}>{label}</div>
      <div style={summaryValueStyle}>{value}</div>
    </article>
  )
}

// Function: PredictionRow
function PredictionRow({ prediction, onDelete }) {
  const homeProb = Math.round(prediction.home_win_probability * 100)
  const awayProb = Math.round(prediction.away_win_probability * 100)
  const confidencePct = Math.max(homeProb, awayProb)

  return (
    <div className="history-row" style={historyRowStyle}>
      <div style={{ minWidth: 0 }}>
        <div style={{ fontSize: 14, fontWeight: 800, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>{prediction.home_team}</div>
        <div style={{ fontSize: 12, color: 'var(--muted)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>vs {prediction.away_team}</div>
      </div>

      <div>
        <div style={{ fontSize: 13, fontWeight: 800, color: 'var(--accent)', overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {prediction.predicted_winner}
        </div>
        <div style={{ fontSize: 11, color: 'var(--muted)' }}>predicted winner</div>
      </div>

      <div>
        <div style={{ display: 'flex', justifyContent: 'space-between', gap: 8, fontSize: 11, color: 'var(--muted)', marginBottom: 5 }}>
          <span>{homeProb}% home</span>
          <span>{awayProb}% away</span>
        </div>
        <div style={{ height: 7, background: 'var(--surface)', borderRadius: 999, overflow: 'hidden', border: '1px solid rgba(255,255,255,0.08)' }}>
          <div style={{ height: '100%', width: `${homeProb}%`, background: 'var(--accent)', borderRadius: 999 }} />
        </div>
      </div>

      <div>
        <span style={confidenceStyle(prediction.confidence)}>{prediction.confidence}</span>
        <div style={{ color: 'var(--muted)', fontSize: 11, marginTop: 4 }}>{confidencePct}% max</div>
      </div>

      <div style={{ fontSize: 12, color: 'var(--muted)' }}>
        {new Date(prediction.created_at).toLocaleDateString()}
      </div>

      <button onClick={onDelete} aria-label="Delete prediction" style={deleteButtonStyle}>
        Delete
      </button>
    </div>
  )
}

// Function: EmptyState
function EmptyState({ text, action }) {
  return (
    <div style={emptyStateStyle}>
      <div>{text}</div>
      {action && <div style={{ marginTop: 12 }}>{action}</div>}
    </div>
  )
}

// Function: confidenceStyle
const confidenceStyle = confidence => ({
  display: 'inline-flex',
  alignItems: 'center',
  minHeight: 26,
  padding: '0 10px',
  borderRadius: 999,
  fontSize: 12,
  fontWeight: 800,
  color: confidence === 'High' ? 'var(--accent)' : confidence === 'Medium' ? 'var(--text)' : 'var(--muted)',
  background: confidence === 'High' ? 'rgba(230,237,243,0.12)' : 'rgba(255,255,255,0.04)',
  border: '1px solid rgba(255,255,255,0.10)',
})

const headerStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 18,
  alignItems: 'flex-start',
  marginBottom: '1.5rem',
  flexWrap: 'wrap',
}

const sectionLabel = {
  fontSize: 11,
  color: 'var(--muted)',
  textTransform: 'uppercase',
  letterSpacing: 1,
  marginBottom: 8,
  fontWeight: 800,
}

const titleStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 38,
  lineHeight: 1,
  color: 'var(--text)',
}

const subtitleStyle = {
  color: 'var(--muted)',
  fontSize: 14,
  marginTop: 8,
}

const primaryActionStyle = {
  minHeight: 44,
  display: 'inline-flex',
  alignItems: 'center',
  justifyContent: 'center',
  background: 'var(--accent)',
  color: '#05070a',
  borderRadius: 8,
  padding: '0 1rem',
  fontSize: 14,
  fontWeight: 800,
}

const summaryGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
  gap: 12,
  marginBottom: '1rem',
}

const summaryCardStyle = {
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1rem',
}

const summaryLabelStyle = {
  color: 'var(--muted)',
  fontSize: 11,
  fontWeight: 800,
  textTransform: 'uppercase',
  letterSpacing: 1,
  marginBottom: 8,
}

const summaryValueStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 30,
  lineHeight: 1,
  color: 'var(--text)',
}

const panelStyle = {
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1rem',
}

const panelHeaderStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'flex-start',
  gap: 12,
  marginBottom: 14,
  flexWrap: 'wrap',
}

const panelTitleStyle = {
  fontSize: 13,
  fontWeight: 800,
  color: 'var(--text)',
  textTransform: 'uppercase',
  letterSpacing: 1,
}

const panelSubtitleStyle = {
  color: 'var(--muted)',
  fontSize: 13,
  marginTop: 3,
}

const historyHeadStyle = {
  display: 'grid',
  gridTemplateColumns: 'minmax(180px, 1.3fr) minmax(150px, 1fr) minmax(170px, 1fr) 110px 90px 78px',
  gap: 12,
  padding: '0 0.85rem 0.65rem',
  color: 'var(--muted)',
  fontSize: 11,
  fontWeight: 800,
  textTransform: 'uppercase',
  letterSpacing: 1,
}

const historyRowStyle = {
  display: 'grid',
  gridTemplateColumns: 'minmax(180px, 1.3fr) minmax(150px, 1fr) minmax(170px, 1fr) 110px 90px 78px',
  alignItems: 'center',
  gap: 12,
  background: 'var(--surface)',
  border: '1px solid rgba(255,255,255,0.08)',
  borderRadius: 8,
  padding: '0.85rem',
}

const deleteButtonStyle = {
  minHeight: 34,
  background: 'transparent',
  border: '1px solid rgba(255,255,255,0.12)',
  borderRadius: 8,
  padding: '0 10px',
  color: 'var(--muted)',
  fontSize: 12,
  fontWeight: 700,
}

const emptyStateStyle = {
  minHeight: 220,
  display: 'flex',
  flexDirection: 'column',
  alignItems: 'center',
  justifyContent: 'center',
  color: 'var(--muted)',
  fontSize: 14,
  textAlign: 'center',
  border: '1px dashed rgba(255,255,255,0.14)',
  borderRadius: 8,
  background: 'rgba(255,255,255,0.02)',
}

const textLinkStyle = {
  color: 'var(--accent2)',
  fontWeight: 800,
}

const paginationStyle = {
  display: 'flex',
  gap: 8,
  marginTop: '1.5rem',
  justifyContent: 'center',
  alignItems: 'center',
}

// Function: pageBtn
const pageBtn = disabled => ({
  minHeight: 36,
  padding: '0 14px',
  fontSize: 13,
  fontWeight: 700,
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.12)',
  borderRadius: 8,
  color: disabled ? 'var(--muted)' : 'var(--text)',
  cursor: disabled ? 'not-allowed' : 'pointer',
})
