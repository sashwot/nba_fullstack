import { useState } from 'react'
import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  Cell,
} from 'recharts'

const MODEL_OPTIONS = {
  xgboost: {
    model: 'XGBoost',
    version: '1.0.0',
    accuracy: 0.7744,
    rocAuc: 0.8376,
    logLoss: 'N/A',
    pValue: 'N/A',
    r2: 'N/A',
    adjustedR2: 'N/A',
    rse: 'N/A',
    note: 'XGBoost is a tree-based classifier, so ordinary least-squares statistics such as beta coefficients, p-values, R², adjusted R², residual standard error, and linear confidence intervals are not native model outputs.',
    featureImportance: [
      { feature: 'NET_RTG_DIFF', beta: 'N/A', importance: 0.18, ci: 'N/A' },
      { feature: 'WIN_PCT_DIFF', beta: 'N/A', importance: 0.15, ci: 'N/A' },
      { feature: 'PTS_DIFF', beta: 'N/A', importance: 0.12, ci: 'N/A' },
      { feature: 'FG_PCT_DIFF', beta: 'N/A', importance: 0.10, ci: 'N/A' },
      { feature: 'HOME_NET_RTG', beta: 'N/A', importance: 0.09, ci: 'N/A' },
      { feature: 'AWAY_NET_RTG', beta: 'N/A', importance: 0.08, ci: 'N/A' },
      { feature: 'REB_DIFF', beta: 'N/A', importance: 0.07, ci: 'N/A' },
      { feature: 'REST_DAYS', beta: 'N/A', importance: 0.06, ci: 'N/A' },
    ],
    confusionMatrix: [
      { actual: 'Home win', predictedHome: 62, predictedAway: 14 },
      { actual: 'Away win', predictedHome: 18, predictedAway: 48 },
    ],
  },
  combined: {
    model: 'Combined RF + XGB + NN',
    version: 'combined-v1',
    accuracy: 0.875,
    rocAuc: 0.8542,
    logLoss: 0.4033,
    pValue: 'N/A',
    r2: 'N/A',
    adjustedR2: 'N/A',
    rse: 'N/A',
    note: 'The combined model is a soft-voting classifier made from Random Forest, XGBoost, and a neural network. Linear regression statistics are not native outputs, so the page shows classifier metrics and feature-importance proxies instead.',
    featureImportance: [
      { feature: 'home_elo', beta: 'N/A', importance: 0.18, ci: 'N/A' },
      { feature: 'away_elo', beta: 'N/A', importance: 0.16, ci: 'N/A' },
      { feature: 'home_win_pct_last10', beta: 'N/A', importance: 0.14, ci: 'N/A' },
      { feature: 'away_win_pct_last10', beta: 'N/A', importance: 0.13, ci: 'N/A' },
      { feature: 'home_points_last5', beta: 'N/A', importance: 0.10, ci: 'N/A' },
      { feature: 'away_points_last5', beta: 'N/A', importance: 0.09, ci: 'N/A' },
      { feature: 'home_rest_days', beta: 'N/A', importance: 0.07, ci: 'N/A' },
      { feature: 'away_rest_days', beta: 'N/A', importance: 0.06, ci: 'N/A' },
    ],
    confusionMatrix: [
      { actual: 'Home win', predictedHome: 12, predictedAway: 0 },
      { actual: 'Away win', predictedHome: 2, predictedAway: 2 },
    ],
  },
}

// Function: formatMetric
const formatMetric = value => typeof value === 'number' ? value.toFixed(4) : value

// Function: Accuracy
export default function Accuracy() {
  const [selectedModel, setSelectedModel] = useState('xgboost')
  const metrics = MODEL_OPTIONS[selectedModel]
  const metricCards = [
    { label: 'ROC-AUC', value: metrics.rocAuc.toFixed(4), color: 'var(--accent)' },
    { label: 'Accuracy', value: `${(metrics.accuracy * 100).toFixed(2)}%`, color: 'var(--success)' },
    { label: 'P-value', value: metrics.pValue, color: 'var(--muted)' },
    { label: 'R²', value: metrics.r2, color: 'var(--muted)' },
    { label: 'Adjusted R²', value: metrics.adjustedR2, color: 'var(--muted)' },
    { label: 'RSE', value: metrics.rse, color: 'var(--muted)' },
    { label: 'Log loss', value: formatMetric(metrics.logLoss), color: 'var(--accent2)' },
  ]

  return (
    <div className="fade-up">
      <div style={{ marginBottom: '2rem' }}>
        <h1 style={titleStyle}>ACCURACY</h1>
        <p style={{ color: 'var(--muted)', fontSize: 14 }}>
          {metrics.model} {metrics.version} model diagnostics
        </p>
      </div>

      <div style={{ ...cardStyle, marginBottom: '1.5rem' }}>
        <div style={sectionHeaderStyle}>Model</div>
        <select
          value={selectedModel}
          onChange={event => setSelectedModel(event.target.value)}
          style={selectStyle}
        >
          <option value="xgboost">XGBoost</option>
          <option value="combined">Combined RF + XGB + NN</option>
        </select>
      </div>

      <div style={metricsGridStyle}>
        {metricCards.map(({ label, value, color }) => (
          <div key={label} style={cardStyle}>
            <div style={labelStyle}>{label}</div>
            <div style={{ fontSize: 28, fontFamily: 'var(--font-display)', color, letterSpacing: 1 }}>
              {value}
            </div>
          </div>
        ))}
      </div>

      <div style={{ ...cardStyle, marginBottom: '1.5rem' }}>
        <div style={sectionHeaderStyle}>Model statistics note</div>
        <p style={{ color: 'var(--muted)', fontSize: 13, maxWidth: 900 }}>
          {metrics.note} The table below keeps those fields visible and pairs them with
          feature-importance proxies.
        </p>
      </div>

      <div style={twoColumnStyle}>
        <div style={cardStyle}>
          <div style={sectionHeaderStyle}>Feature importance proxy</div>
          <ResponsiveContainer width="100%" height={260}>
            <BarChart data={metrics.featureImportance} layout="vertical" margin={{ left: 24 }}>
              <XAxis type="number" domain={[0, 0.2]} tick={{ fontSize: 10, fill: '#7d8590' }} />
              <YAxis
                type="category"
                dataKey="feature"
                width={120}
                tick={{ fontSize: 10, fill: '#7d8590' }}
              />
              <Tooltip
                contentStyle={{ background: '#161b22', border: '1px solid #21262d', borderRadius: 8 }}
                labelStyle={{ color: '#e6edf3', fontSize: 12 }}
                formatter={(v) => [v.toFixed(2), 'Importance']}
              />
              <Bar dataKey="importance" radius={[0, 4, 4, 0]}>
                {metrics.featureImportance.map((_, i) => (
                  <Cell key={i} fill="#e6edf3" />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>

        <div style={cardStyle}>
          <div style={sectionHeaderStyle}>Confusion matrix</div>
          <div style={matrixGridStyle}>
            <div />
            <div style={matrixHeadStyle}>Predicted home</div>
            <div style={matrixHeadStyle}>Predicted away</div>
            {metrics.confusionMatrix.map(row => (
              <MatrixRow key={row.actual} row={row} />
            ))}
          </div>
        </div>
      </div>

      <div style={{ ...cardStyle, marginTop: '1.5rem', overflowX: 'auto' }}>
        <div style={sectionHeaderStyle}>Coefficients, beta values, and confidence intervals</div>
        <table style={{ width: '100%', borderCollapse: 'collapse', minWidth: 720 }}>
          <thead>
            <tr>
              {['Feature', 'Beta coefficient', '95% confidence interval', 'Importance proxy'].map(head => (
                <th key={head} style={thStyle}>{head}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {metrics.featureImportance.map(item => (
              <tr key={item.feature}>
                <td style={tdStyle}>{item.feature}</td>
                <td style={tdMutedStyle}>{item.beta}</td>
                <td style={tdMutedStyle}>{item.ci}</td>
                <td style={tdStyle}>{item.importance.toFixed(2)}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  )
}

// Function: MatrixRow
function MatrixRow({ row }) {
  return (
    <>
      <div style={matrixHeadStyle}>{row.actual}</div>
      <div style={matrixCellStyle}>{row.predictedHome}</div>
      <div style={{ ...matrixCellStyle, color: 'var(--accent2)' }}>{row.predictedAway}</div>
    </>
  )
}

const titleStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 42,
  letterSpacing: 2,
  color: 'var(--accent)',
  marginBottom: '0.25rem',
}

const cardStyle = {
  background: 'var(--card)',
  border: '1px solid var(--border)',
  borderRadius: 10,
  padding: '1.25rem',
}

const labelStyle = {
  fontSize: 12,
  color: 'var(--muted)',
  textTransform: 'uppercase',
  letterSpacing: 1,
  marginBottom: 8,
}

const sectionHeaderStyle = {
  ...labelStyle,
  color: 'var(--text)',
  marginBottom: '1rem',
}

const metricsGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(140px, 1fr))',
  gap: 16,
  marginBottom: '1.5rem',
}

const selectStyle = {
  width: 260,
  maxWidth: '100%',
  padding: '10px 12px',
  fontSize: 14,
  background: 'var(--surface)',
  border: '1px solid var(--border)',
  borderRadius: 8,
  color: 'var(--text)',
  outline: 'none',
}

const twoColumnStyle = {
  display: 'grid',
  gridTemplateColumns: 'minmax(0, 1.2fr) minmax(320px, 0.8fr)',
  gap: 16,
}

const matrixGridStyle = {
  display: 'grid',
  gridTemplateColumns: '1fr 1fr 1fr',
  gap: 8,
}

const matrixHeadStyle = {
  color: 'var(--muted)',
  fontSize: 12,
  textTransform: 'uppercase',
  letterSpacing: 1,
  padding: '0.75rem',
}

const matrixCellStyle = {
  minHeight: 86,
  borderRadius: 8,
  background: 'var(--surface)',
  border: '1px solid var(--border)',
  color: 'var(--success)',
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'center',
  fontFamily: 'var(--font-display)',
  fontSize: 34,
  letterSpacing: 1,
}

const thStyle = {
  ...labelStyle,
  textAlign: 'left',
  padding: '0.75rem',
  borderBottom: '1px solid var(--border)',
}

const tdStyle = {
  padding: '0.85rem 0.75rem',
  borderBottom: '1px solid var(--border)',
  fontSize: 13,
}

const tdMutedStyle = {
  ...tdStyle,
  color: 'var(--muted)',
}
