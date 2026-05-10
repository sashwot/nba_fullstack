import { useState, useEffect } from 'react'
import { Link } from 'react-router-dom'
import { getStats, getHistory } from '../api/client'
import useAuthStore from '../hooks/useAuth'
import { BarChart, Bar, XAxis, YAxis, Tooltip, ResponsiveContainer, Cell } from 'recharts'

const MODEL_ACCURACY = [
  { name: 'XGBoost', version: 'v1.0.0', accuracy: '77.4%', color: 'var(--success)' },
  { name: 'Combined RF + XGB + NN', version: 'combined-v1', accuracy: '87.5%', color: 'var(--accent)' },
]

export default function Dashboard() {
  const { user }          = useAuthStore()
  const [stats, setStats] = useState(null)
  const [recent, setRecent] = useState([])

  useEffect(() => {
    getStats().then(r => setStats(r.data)).catch(() => {})
    getHistory(1, 5).then(r => setRecent(r.data.predictions)).catch(() => {})
  }, [])

  const chartData = recent.map(p => ({
    name: `${p.home_team.split(' ').pop()} vs ${p.away_team.split(' ').pop()}`,
    home: Math.round(p.home_win_probability * 100),
    away: Math.round(p.away_win_probability * 100),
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
      <div style={{ display: 'grid', gridTemplateColumns: 'repeat(4, 1fr)', gap: 16, marginBottom: '2rem' }}>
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
      <div style={{ display: 'grid', gridTemplateColumns: '1fr 300px', gap: 16 }}>
        {/* Chart */}
        <div style={{
          background: 'var(--card)', border: '1px solid var(--border)',
          borderRadius: 10, padding: '1.5rem',
        }}>
          <h2 style={{ fontSize: 14, fontWeight: 500, marginBottom: '1.5rem', color: 'var(--muted)', textTransform: 'uppercase', letterSpacing: 1 }}>
            Recent predictions — win probability
          </h2>
          {chartData.length > 0 ? (
            <ResponsiveContainer width="100%" height={220}>
              <BarChart data={chartData} barSize={16}>
                <XAxis dataKey="name" tick={{ fontSize: 10, fill: '#7d8590' }} />
                <YAxis domain={[0, 100]} tick={{ fontSize: 10, fill: '#7d8590' }} unit="%" />
                <Tooltip
                  contentStyle={{ background: '#161b22', border: '1px solid #21262d', borderRadius: 8 }}
                  labelStyle={{ color: '#e6edf3', fontSize: 12 }}
                  formatter={(v) => [`${v}%`]}
                />
                <Bar dataKey="home" name="Home" radius={[4,4,0,0]}>
                  {chartData.map((_, i) => <Cell key={i} fill="rgb(232, 219, 32)" />)}
                </Bar>
                <Bar dataKey="away" name="Away" radius={[4,4,0,0]}>
                  {chartData.map((_, i) => <Cell key={i} fill="#7e6fc9" />)}
                </Bar>
              </BarChart>
            </ResponsiveContainer>
          ) : (
            <div style={{ height: 220, display: 'flex', alignItems: 'center', justifyContent: 'center', color: 'var(--muted)', fontSize: 14 }}>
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
