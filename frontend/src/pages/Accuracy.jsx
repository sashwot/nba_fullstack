import { useState } from 'react'
import {
  BarChart,
  Bar,
  Cell,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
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

const MODEL_KEYS = Object.keys(MODEL_OPTIONS)

// Function: formatMetric
const formatMetric = value => typeof value === 'number' ? value.toFixed(4) : value

// Function: Accuracy
export default function Accuracy() {
  const [selectedModel, setSelectedModel] = useState('combined')
  const metrics = MODEL_OPTIONS[selectedModel]
  const metricCards = [
    { label: 'Accuracy', value: `${(metrics.accuracy * 100).toFixed(2)}%`, note: 'Correct predictions' },
    { label: 'ROC-AUC', value: metrics.rocAuc.toFixed(4), note: 'Classifier separation' },
    { label: 'Log loss', value: formatMetric(metrics.logLoss), note: 'Probability calibration' },
  ]

  return (
    <div className="fade-up" style={{ maxWidth: 1180 }}>
      <section style={headerStyle}>
        <div>
          <div style={sectionLabel}>Model diagnostics</div>
          <h1 style={titleStyle}>Accuracy report</h1>
          <p style={subtitleStyle}>Compare model quality, feature importance, and prediction outcomes.</p>
        </div>
        <div style={modelSwitchStyle}>
          {MODEL_KEYS.map(key => (
            <button
              key={key}
              type="button"
              onClick={() => setSelectedModel(key)}
              style={modelButtonStyle(selectedModel === key)}
            >
              {MODEL_OPTIONS[key].model}
            </button>
          ))}
        </div>
      </section>

      <section style={selectedModelStyle}>
        <div>
          <div style={sectionLabel}>Selected model</div>
          <h2 style={modelTitleStyle}>{metrics.model}</h2>
          <p style={subtitleStyle}>Version {metrics.version}</p>
        </div>
        <div style={scoreBadgeStyle}>
          <span style={{ color: 'var(--muted)', fontSize: 12 }}>Accuracy</span>
          <strong>{(metrics.accuracy * 100).toFixed(2)}%</strong>
        </div>
      </section>

      <section style={metricsGridStyle}>
        {metricCards.map(({ label, value, note }) => (
          <article key={label} style={cardStyle}>
            <div style={labelStyle}>{label}</div>
            <div style={metricValueStyle}>{value}</div>
            <div style={metricNoteStyle}>{note}</div>
          </article>
        ))}
      </section>

      <section className="accuracy-grid" style={twoColumnStyle}>
        <article style={cardStyle}>
          <div style={panelHeaderStyle}>
            <div>
              <h2 style={panelTitleStyle}>Feature importance</h2>
              <p style={panelSubtitleStyle}>Largest model inputs by importance proxy.</p>
            </div>
          </div>
          <ResponsiveContainer width="100%" height={290}>
            <BarChart data={metrics.featureImportance} layout="vertical" margin={{ top: 4, right: 12, bottom: 4, left: 20 }}>
              <XAxis type="number" domain={[0, 0.2]} tick={{ fontSize: 11, fill: '#9aa4af' }} axisLine={false} tickLine={false} />
              <YAxis type="category" dataKey="feature" width={138} tick={{ fontSize: 11, fill: '#e6edf3' }} axisLine={false} tickLine={false} />
              <Tooltip
                contentStyle={{ background: '#161b22', border: '1px solid #21262d', borderRadius: 8 }}
                labelStyle={{ color: '#e6edf3', fontSize: 12 }}
                formatter={value => [value.toFixed(2), 'Importance']}
              />
              <Bar dataKey="importance" radius={[0, 6, 6, 0]}>
                {metrics.featureImportance.map((_, index) => (
                  <Cell key={index} fill={index < 3 ? '#e6edf3' : '#58a6ff'} />
                ))}
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </article>

        <article style={cardStyle}>
          <div style={panelHeaderStyle}>
            <div>
              <h2 style={panelTitleStyle}>Confusion matrix</h2>
              <p style={panelSubtitleStyle}>Actual outcomes compared with predicted outcomes.</p>
            </div>
          </div>
          <div style={matrixGridStyle}>
            <div />
            <div style={matrixHeadStyle}>Predicted home</div>
            <div style={matrixHeadStyle}>Predicted away</div>
            {metrics.confusionMatrix.map(row => (
              <MatrixRow key={row.actual} row={row} />
            ))}
          </div>
        </article>
      </section>

      <section style={cardStyle}>
        <div style={panelHeaderStyle}>
          <div>
            <h2 style={panelTitleStyle}>Statistical context</h2>
            <p style={panelSubtitleStyle}>{metrics.note}</p>
          </div>
        </div>

        <div style={{ overflowX: 'auto' }}>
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
      </section>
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

const headerStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'flex-start',
  gap: 18,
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

const modelSwitchStyle = {
  display: 'flex',
  gap: 8,
  flexWrap: 'wrap',
  justifyContent: 'flex-end',
}

// Function: modelButtonStyle
const modelButtonStyle = active => ({
  minHeight: 40,
  padding: '0 12px',
  borderRadius: 8,
  border: `1px solid ${active ? 'rgba(230,237,243,0.35)' : 'rgba(255,255,255,0.12)'}`,
  background: active ? 'rgba(230,237,243,0.12)' : 'var(--card)',
  color: active ? 'var(--text)' : 'var(--muted)',
  fontSize: 13,
  fontWeight: 800,
})

const selectedModelStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
  gap: 16,
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1rem 1.25rem',
  marginBottom: '1rem',
  flexWrap: 'wrap',
}

const modelTitleStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 30,
  lineHeight: 1,
  color: 'var(--text)',
}

const scoreBadgeStyle = {
  minWidth: 150,
  display: 'flex',
  flexDirection: 'column',
  gap: 2,
  background: 'var(--surface)',
  border: '1px solid rgba(255,255,255,0.10)',
  borderRadius: 8,
  padding: '0.75rem 1rem',
  fontSize: 22,
  color: 'var(--accent)',
}

const cardStyle = {
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1.25rem',
}

const metricsGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(170px, 1fr))',
  gap: 12,
  marginBottom: '1rem',
}

const labelStyle = {
  fontSize: 11,
  color: 'var(--muted)',
  textTransform: 'uppercase',
  letterSpacing: 1,
  marginBottom: 8,
  fontWeight: 800,
}

const metricValueStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 30,
  lineHeight: 1,
  color: 'var(--text)',
}

const metricNoteStyle = {
  color: 'var(--muted)',
  fontSize: 12,
  marginTop: 8,
}

const twoColumnStyle = {
  display: 'grid',
  gridTemplateColumns: 'minmax(0, 1.15fr) minmax(320px, 0.85fr)',
  gap: 16,
  marginBottom: '1rem',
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
  maxWidth: 780,
}

const matrixGridStyle = {
  display: 'grid',
  gridTemplateColumns: '1fr 1fr 1fr',
  gap: 8,
}

const matrixHeadStyle = {
  color: 'var(--muted)',
  fontSize: 11,
  textTransform: 'uppercase',
  letterSpacing: 1,
  padding: '0.75rem',
  fontWeight: 800,
}

const matrixCellStyle = {
  minHeight: 86,
  borderRadius: 8,
  background: 'var(--surface)',
  border: '1px solid rgba(255,255,255,0.09)',
  color: 'var(--accent)',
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
  borderBottom: '1px solid rgba(255,255,255,0.09)',
}

const tdStyle = {
  padding: '0.85rem 0.75rem',
  borderBottom: '1px solid rgba(255,255,255,0.09)',
  fontSize: 13,
}

const tdMutedStyle = {
  ...tdStyle,
  color: 'var(--muted)',
}
