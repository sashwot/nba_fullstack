import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { getStats, getHistory } from '../api/client'
import useAuthStore from '../hooks/useAuth'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, CartesianGrid } from 'recharts'

const MODEL_ACCURACY = [
  { name: 'XGBoost', version: 'v1.0.0', accuracy: '77.4%', color: 'var(--success)' },
  { name: 'Combined RF + XGB + NN', version: 'combined-v1', accuracy: '87.5%', color: 'var(--accent)' },
]

// Function: Dashboard
export default function Dashboard() {
  const { user }          = useAuthStore()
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

  return (
    <div className="fade-up">
      {/* Header */}
      <div style={{ marginBottom: '2rem' }}>
        <h1 style={{ fontFamily: 'var(--font-display)', fontSize: 42, letterSpacing: 2, color: 'var(--accent)' }}>
          DASHBOARD
        </h1>
        <p style={{ color: 'var(--muted)', fontSize: 14 }}>
          Welcome back, <strong style={{ color: 'var(--text)' }}>{user?.username}</strong>
        </p>
      </div>

      {/* Stat cards */}
      <div style={statsGridStyle}>
        {[
          { label: 'Total Predictions', value: stats?.total ?? '—', color: 'var(--accent)' },
          { label: 'Home Win Rate',     value: stats ? `${stats.home_win_rate}%` : '—', color: 'var(--success)' },
          { label: 'High Confidence',   value: stats?.high_confidence ?? '—', color: '#a371f7' },
          { label: 'Avg Home Prob',     value: stats ? `${stats.avg_home_prob}%` : '—', color: 'var(--accent2)' },
        ].map(({ label, value, color }) => (
          <div key={label} style={{
            background: 'var(--card)', border: '1px solid var(--border)',
            borderRadius: 10, padding: '1.25rem',
          }}>
            <div style={{ fontSize: 12, color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: 1, marginBottom: 8 }}>
              {label}
            </div>
            <div style={{ fontSize: 28, fontFamily: 'var(--font-display)', color, letterSpacing: 1 }}>
              {value}
            </div>
          </div>
        ))}
      </div>

      {/* Chart + CTA */}
      <div style={dashboardGridStyle}>
        <div style={chartCardStyle}>
          <div style={chartHeaderStyle}>
            <div>
              <h2 style={chartTitleStyle}>Recent predictions</h2>
              <p style={chartSubtitleStyle}>Win probability by matchup</p>
            </div>
            <div style={chartLegendStyle}>
              <span style={legendItemStyle}><span style={legendDotStyle('#e6edf3')} />Home</span>
              <span style={legendItemStyle}><span style={legendDotStyle('#7e6fc9')} />Away</span>
            </div>
          </div>

          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={260}>
              <BarChart
                data={chartData}
                layout="vertical"
                margin={{ top: 4, right: 16, bottom: 6, left: 18 }}
                barCategoryGap={14}
              >
                <CartesianGrid horizontal={false} stroke="rgba(255,255,255,0.06)" />
                <XAxis
                  type="number"
                  domain={[0, 100]}
                  tick={{ fontSize: 11, fill: '#7d8590' }}
                  tickFormatter={value => `${value}%`}
                  axisLine={false}
                  tickLine={false}
                />
                <YAxis
                  dataKey="name"
                  type="category"
                  width={116}
                  tick={{ fontSize: 12, fill: '#e6edf3' }}
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip
                  cursor={{ fill: 'rgba(255,255,255,0.04)' }}
                  content={<ProbabilityTooltip />}
                />
                <Bar dataKey="home" name="Home" stackId="probability" fill="#e6edf3" radius={[6, 0, 0, 6]} />
                <Bar dataKey="away" name="Away" stackId="probability" fill="#7e6fc9" radius={[0, 6, 6, 0]} />
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div style={{ height: 260, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--muted)', fontSize: 14 }}>
              No predictions yet
            </div>
          )}
        </div>

        {/* Quick Actions */}
        <div style={{ display: 'flex', flexDirection: 'column', gap: 12 }}>
          <Link to="/predict" style={{
            background: 'var(--accent)', color: '#000',
            borderRadius: 10, padding: '1.5rem',
            display: 'block', fontWeight: 600, fontSize: 15,
            border: 'none',
          }}>
            <div style={{ fontFamily: 'var(--font-display)', fontSize: 28, letterSpacing: 1, marginBottom: 4 }}>PREDICT</div>
            <div style={{ fontSize: 13, fontWeight: 400, opacity: 0.7 }}>Run a new game prediction →</div>
          </Link>

          <Link to="/history" style={{
            background: 'var(--card)', color: 'var(--text)',
            border: '1px solid var(--border)', borderRadius: 10, padding: '1.5rem', display: 'block',
          }}>
            <div style={{ fontFamily: 'var(--font-display)', fontSize: 28, letterSpacing: 1, marginBottom: 4 }}>HISTORY</div>
            <div style={{ fontSize: 13, color: 'var(--muted)' }}>View past predictions →</div>
          </Link>

          <div style={{
            background: 'var(--card)', border: '1px solid var(--border)',
            borderRadius: 10, padding: '1.25rem',
          }}>
            <div style={{ fontSize: 12, color: 'var(--muted)', marginBottom: 12 }}>Model accuracy</div>
            {MODEL_ACCURACY.map(model => (
              <div key={model.name} style={{ marginBottom: model.name === 'XGBoost' ? 12 : 0 }}>
                <div style={{ fontSize: 13, fontWeight: 500 }}>{model.name}</div>
                <div style={{ fontSize: 11, color: 'var(--muted)', marginTop: 2 }}>{model.version}</div>
                <div style={{ fontSize: 12, color: model.color, marginTop: 4 }}>● {model.accuracy} accuracy</div>
              </div>
            ))}
          </div>
        </div>
      </div>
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
        <strong style={{ color: '#7e6fc9' }}>{row.away}%</strong>
      </div>
      <div style={{ marginTop: 8, paddingTop: 8, borderTop: '1px solid rgba(255,255,255,0.09)', fontSize: 12 }}>
        Predicted: <strong>{row.winner}</strong>
      </div>
    </div>
  )
}

const dashboardGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(min(100%, 340px), 1fr))',
  gap: 16,
  alignItems: 'start',
}

const statsGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
  gap: 16,
  marginBottom: '2rem',
}

const chartCardStyle = {
  background: 'linear-gradient(180deg, rgba(21,22,41,0.98), rgba(17,19,24,0.98))',
  border: '1px solid var(--border)',
  borderRadius: 10,
  padding: '1.25rem 1.25rem 1rem',
  boxShadow: '0 18px 45px rgba(0,0,0,0.22)',
}

const chartHeaderStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  gap: 16,
  alignItems: 'flex-start',
  marginBottom: 12,
}

const chartTitleStyle = {
  fontSize: 14,
  fontWeight: 700,
  marginBottom: 2,
  color: 'var(--text)',
  textTransform: 'uppercase',
  letterSpacing: 1,
}

const chartSubtitleStyle = {
  color: 'var(--muted)',
  fontSize: 13,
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
  width: 9,
  height: 9,
  borderRadius: 999,
  background: color,
  boxShadow: `0 0 14px ${color}`,
})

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
