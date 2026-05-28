import { useEffect, useState } from 'react'
import { Link } from 'react-router-dom'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'
import { getStats, getHistory } from '../api/client'
import useAuthStore from '../hooks/useAuth'

const MODEL_ACCURACY = [
  { name: 'Combined RF + XGB + NN', version: 'combined-v1', accuracy: '87.5%', label: 'Best model' },
  { name: 'XGBoost', version: 'v1.0.0', accuracy: '77.4%', label: 'Fast baseline' },
]

// Function: Dashboard
export default function Dashboard() {
  const { user } = useAuthStore()
  const [stats, setStats] = useState(null)
  const [recent, setRecent] = useState([])

  useEffect(() => {
    getStats().then(r => setStats(r.data)).catch(() => {})
    getHistory(1, 5).then(r => setRecent(r.data.predictions)).catch(() => {})
  }, [])

  const chartData = recent.map(p => ({
    name: `${shortTeamName(p.home_team)} vs ${shortTeamName(p.away_team)}`,
    homeTeam: p.home_team,
    awayTeam: p.away_team,
    home: Math.round(p.home_win_probability * 100),
    away: Math.round(p.away_win_probability * 100),
    winner: p.predicted_winner,
  }))

  const statCards = [
    { label: 'Total predictions', value: stats?.total ?? '-', note: 'Saved matchups' },
    { label: 'High confidence', value: stats?.high_confidence ?? '-', note: 'Strongest picks' },
    { label: 'Avg home prob', value: stats ? `${stats.avg_home_prob}%` : '-', note: 'Across history' },
    { label: 'Home win rate', value: stats ? `${stats.home_win_rate}%` : '-', note: 'Home picks' },
  ]

  return (
    <div className="fade-up" style={{ maxWidth: 1180 }}>
      <section style={heroStyle}>
        <div>
          <p style={eyebrowStyle}>Prediction overview</p>
          <h1 style={heroTitleStyle}>Welcome back, {user?.username || 'analyst'}</h1>
          <p style={heroCopyStyle}>Track recent picks, model confidence, and the next prediction to run.</p>
        </div>
        <Link to="/predict" style={primaryActionStyle}>
          <span style={{ fontSize: 12, textTransform: 'uppercase', letterSpacing: 1, opacity: 0.72 }}>Primary action</span>
          <strong style={{ fontFamily: 'var(--font-display)', fontSize: 30, lineHeight: 1 }}>Run prediction</strong>
        </Link>
      </section>

      <section style={statsGridStyle}>
        {statCards.map(({ label, value, note }) => (
          <article key={label} style={statCardStyle}>
            <div style={statLabelStyle}>{label}</div>
            <div style={statValueStyle}>{value}</div>
            <div style={statNoteStyle}>{note}</div>
          </article>
        ))}
      </section>

      <section className="dashboard-grid" style={dashboardGridStyle}>
        <div style={mainColumnStyle}>
          <article style={panelStyle}>
            <div style={sectionHeaderStyle}>
              <div>
                <h2 style={sectionTitleStyle}>Recent predictions</h2>
                <p style={sectionSubtitleStyle}>Win probability by matchup</p>
              </div>
              <div style={chartLegendStyle}>
                <span style={legendItemStyle}><span style={legendDotStyle('#e6edf3')} />Home</span>
                <span style={legendItemStyle}><span style={legendDotStyle('#58a6ff')} />Away</span>
              </div>
            </div>

            {chartData.length > 0 ? (
              <ResponsiveContainer width="100%" height={280}>
                <BarChart
                  data={chartData}
                  layout="vertical"
                  margin={{ top: 4, right: 16, bottom: 4, left: 18 }}
                  barCategoryGap={14}
                >
                  <CartesianGrid horizontal={false} stroke="rgba(255,255,255,0.06)" />
                  <XAxis
                    type="number"
                    domain={[0, 100]}
                    tick={{ fontSize: 11, fill: '#9aa4af' }}
                    tickFormatter={value => `${value}%`}
                    axisLine={false}
                    tickLine={false}
                  />
                  <YAxis
                    dataKey="name"
                    type="category"
                    width={122}
                    tick={{ fontSize: 12, fill: '#e6edf3' }}
                    axisLine={false}
                    tickLine={false}
                  />
                  <Tooltip cursor={{ fill: 'rgba(255,255,255,0.04)' }} content={<ProbabilityTooltip />} />
                  <Bar dataKey="home" name="Home" stackId="probability" fill="#e6edf3" radius={[6, 0, 0, 6]} />
                  <Bar dataKey="away" name="Away" stackId="probability" fill="#58a6ff" radius={[0, 6, 6, 0]} />
                </BarChart>
              </ResponsiveContainer>
            ) : (
              <EmptyState text="No predictions yet" />
            )}
          </article>

          <article style={panelStyle}>
            <div style={sectionHeaderStyle}>
              <div>
                <h2 style={sectionTitleStyle}>Latest picks</h2>
                <p style={sectionSubtitleStyle}>Exact outcomes from your recent history</p>
              </div>
              <Link to="/history" style={textLinkStyle}>View history</Link>
            </div>

            {recent.length > 0 ? (
              <div style={{ display: 'grid', gap: 8 }}>
                {recent.map(prediction => (
                  <PredictionRow key={prediction.id} prediction={prediction} />
                ))}
              </div>
            ) : (
              <EmptyState text="Run a prediction to build your history" compact />
            )}
          </article>
        </div>

        <aside style={sideColumnStyle}>
          <article style={panelStyle}>
            <h2 style={sectionTitleStyle}>Model accuracy</h2>
            <p style={sectionSubtitleStyle}>Backtested model performance</p>
            <div style={{ display: 'grid', gap: 10, marginTop: 14 }}>
              {MODEL_ACCURACY.map(model => (
                <div key={model.name} style={modelCardStyle}>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, alignItems: 'baseline' }}>
                    <strong style={{ fontSize: 13 }}>{model.name}</strong>
                    <span style={{ color: 'var(--accent)', fontWeight: 800, fontSize: 13 }}>{model.accuracy}</span>
                  </div>
                  <div style={{ display: 'flex', justifyContent: 'space-between', gap: 12, marginTop: 4 }}>
                    <span style={{ color: 'var(--muted)', fontSize: 12 }}>{model.version}</span>
                    <span style={{ color: 'var(--muted)', fontSize: 12 }}>{model.label}</span>
                  </div>
                </div>
              ))}
            </div>
          </article>

          <article style={panelStyle}>
            <h2 style={sectionTitleStyle}>Quick links</h2>
            <div style={{ display: 'grid', gap: 8, marginTop: 14 }}>
              <Link to="/predict" style={quietLinkStyle}>New prediction</Link>
              <Link to="/accuracy" style={quietLinkStyle}>Accuracy report</Link>
              <Link to="/quality" style={quietLinkStyle}>Data quality</Link>
              <Link to="/watchparty" style={quietLinkStyle}>WatchParty</Link>
            </div>
          </article>
        </aside>
      </section>
    </div>
  )
}

// Function: PredictionRow
function PredictionRow({ prediction }) {
  const homeProb = Math.round(prediction.home_win_probability * 100)
  const awayProb = Math.round(prediction.away_win_probability * 100)
  const confidence = Math.max(homeProb, awayProb)

  return (
    <div style={predictionRowStyle}>
      <div style={{ minWidth: 0 }}>
        <div style={{ fontSize: 13, fontWeight: 700, overflow: 'hidden', textOverflow: 'ellipsis', whiteSpace: 'nowrap' }}>
          {prediction.home_team} vs {prediction.away_team}
        </div>
        <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 2 }}>
          Winner: <span style={{ color: 'var(--text)' }}>{prediction.predicted_winner}</span>
        </div>
      </div>
      <div style={{ textAlign: 'right', flexShrink: 0 }}>
        <div style={{ color: 'var(--accent)', fontSize: 16, fontWeight: 800 }}>{confidence}%</div>
        <div style={{ color: 'var(--muted)', fontSize: 11 }}>{homeProb}% H / {awayProb}% A</div>
      </div>
    </div>
  )
}

// Function: EmptyState
function EmptyState({ text, compact = false }) {
  return (
    <div style={{
      minHeight: compact ? 96 : 280,
      display: 'flex',
      alignItems: 'center',
      justifyContent: 'center',
      color: 'var(--muted)',
      fontSize: 14,
      border: '1px dashed rgba(255,255,255,0.14)',
      borderRadius: 8,
      background: 'rgba(255,255,255,0.02)',
    }}>
      {text}
    </div>
  )
}

// Function: shortTeamName
function shortTeamName(teamName) {
  const parts = teamName.split(' ')
  return parts.length > 1 ? parts.slice(-2).join(' ') : teamName
}

// Function: ProbabilityTooltip
function ProbabilityTooltip({ active, payload }) {
  if (!active || !payload?.length) return null

  const row = payload[0].payload
  return (
    <div style={tooltipStyle}>
      <div style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 8 }}>{row.name}</div>
      <div style={tooltipRowStyle}>
        <span>{row.homeTeam}</span>
        <strong style={{ color: '#e6edf3' }}>{row.home}%</strong>
      </div>
      <div style={tooltipRowStyle}>
        <span>{row.awayTeam}</span>
        <strong style={{ color: '#58a6ff' }}>{row.away}%</strong>
      </div>
      <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px solid rgba(255,255,255,0.09)', fontSize: 12 }}>
        Predicted: <strong>{row.winner}</strong>
      </div>
    </div>
  )
}

const heroStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 18,
  alignItems: 'stretch',
  marginBottom: '1.5rem',
  flexWrap: 'wrap',
}

const eyebrowStyle = {
  color: 'var(--muted)',
  fontSize: 12,
  fontWeight: 800,
  textTransform: 'uppercase',
  letterSpacing: 1,
  marginBottom: 6,
}

const heroTitleStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 38,
  lineHeight: 1,
  color: 'var(--text)',
}

const heroCopyStyle = {
  color: 'var(--muted)',
  fontSize: 14,
  marginTop: 8,
}

const primaryActionStyle = {
  minWidth: 220,
  display: 'flex',
  flexDirection: 'column',
  justifyContent: 'center',
  gap: 8,
  background: 'var(--accent)',
  color: '#05070a',
  borderRadius: 8,
  padding: '1rem 1.25rem',
  border: '1px solid rgba(255,255,255,0.18)',
}

const statsGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
  gap: 12,
  marginBottom: '1.5rem',
}

const statCardStyle = {
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1rem',
}

const statLabelStyle = {
  fontSize: 11,
  color: 'var(--muted)',
  textTransform: 'uppercase',
  letterSpacing: 1,
  marginBottom: 8,
  fontWeight: 800,
}

const statValueStyle = {
  fontSize: 30,
  lineHeight: 1,
  fontFamily: 'var(--font-display)',
  color: 'var(--text)',
}

const statNoteStyle = {
  color: 'var(--muted)',
  fontSize: 12,
  marginTop: 8,
}

const dashboardGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'minmax(0, 1fr) 300px',
  gap: 16,
  alignItems: 'start',
}

const mainColumnStyle = {
  display: 'grid',
  gap: 16,
  minWidth: 0,
}

const sideColumnStyle = {
  display: 'grid',
  gap: 16,
  minWidth: 0,
}

const panelStyle = {
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1rem',
}

const sectionHeaderStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 14,
  alignItems: 'flex-start',
  marginBottom: 14,
  flexWrap: 'wrap',
}

const sectionTitleStyle = {
  fontSize: 13,
  fontWeight: 800,
  color: 'var(--text)',
  textTransform: 'uppercase',
  letterSpacing: 1,
}

const sectionSubtitleStyle = {
  color: 'var(--muted)',
  fontSize: 13,
  marginTop: 3,
}

const chartLegendStyle = {
  display: 'flex',
  gap: 12,
  alignItems: 'center',
  flexWrap: 'wrap',
  justifyContent: 'flex-end',
  paddingTop: 2,
}

const legendItemStyle = {
  display: 'inline-flex',
  alignItems: 'center',
  gap: 6,
  color: 'var(--muted)',
  fontSize: 12,
}

// Function: legendDotStyle
const legendDotStyle = color => ({
  width: 8,
  height: 8,
  borderRadius: 999,
  background: color,
})

const predictionRowStyle = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  gap: 12,
  background: 'var(--surface)',
  border: '1px solid rgba(255,255,255,0.08)',
  borderRadius: 8,
  padding: '0.75rem 0.85rem',
}

const modelCardStyle = {
  background: 'var(--surface)',
  border: '1px solid rgba(255,255,255,0.08)',
  borderRadius: 8,
  padding: '0.85rem',
}

const textLinkStyle = {
  color: 'var(--accent2)',
  fontSize: 13,
  fontWeight: 700,
}

const quietLinkStyle = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  minHeight: 42,
  background: 'var(--surface)',
  border: '1px solid rgba(255,255,255,0.08)',
  borderRadius: 8,
  padding: '0 0.85rem',
  color: 'var(--text)',
  fontSize: 13,
  fontWeight: 700,
}

const tooltipStyle = {
  background: '#161b22',
  border: '1px solid #21262d',
  borderRadius: 8,
  padding: '10px 12px',
  color: 'var(--text)',
  boxShadow: '0 12px 28px rgba(0,0,0,0.35)',
  minWidth: 210,
}

const tooltipRowStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 16,
  fontSize: 13,
  lineHeight: 1.7,
}
