import { useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'
import { getDataQuality } from '../api/client'

const SPORT_OPTIONS = [
  { value: 'nba', label: 'NBA' },
  { value: 'college-football', label: 'College Football' },
]

const VIEW_OPTIONS = [
  { value: 'clean', label: 'Cleaned' },
  { value: 'raw', label: 'Raw' },
]

// Function: Quality
export default function Quality() {
  const [sport, setSport] = useState('nba')
  const [quality, setQuality] = useState(null)
  const [loading, setLoading] = useState(false)
  const [error, setError] = useState('')
  const [reloadKey, setReloadKey] = useState(0)
  const [view, setView] = useState('clean')

  useEffect(() => {
    let active = true
    setLoading(true)
    setError('')
    getDataQuality(sport)
      .then(({ data }) => {
        if (active) setQuality(data)
      })
      .catch(err => {
        const message = err.response?.data?.detail || 'Could not load data quality'
        if (active) {
          setError(message)
          toast.error(message)
        }
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [sport, reloadKey])

  const missingRows = useMemo(() => {
    if (!quality) return []
    const missingValues = view === 'clean'
      ? quality.clean?.missing_values_after
      : quality.check?.missing_values
    return Object.entries(missingValues || {})
      .map(([column, missing]) => ({ column, missing }))
      .sort((a, b) => b.missing - a.missing)
  }, [quality, view])

  const dtypeRows = useMemo(() => {
    if (!quality) return []
    const dataTypes = view === 'clean'
      ? quality.clean?.data_types
      : quality.check?.data_types
    return Object.entries(dataTypes || {})
      .map(([column, type]) => ({ column, type }))
  }, [quality, view])

  const shape = quality?.check?.shape || [0, 0]
  const cleanShape = quality?.clean?.cleaned_shape || [0, 0]
  const activeSummary = view === 'clean' ? quality?.clean?.summary : quality?.check?.summary
  const activePreview = view === 'clean' ? quality?.clean?.preview : quality?.check?.preview
  const activeRows = view === 'clean' ? cleanShape[0] : shape[0]
  const activeColumns = view === 'clean' ? cleanShape[1] : shape[1]
  const droppedCount = quality?.clean?.dropped_columns?.length || 0
  const imputedCount = quality?.clean?.imputed_columns?.length || 0
  const missingTotal = missingRows.reduce((sum, row) => sum + Number(row.missing || 0), 0)

  // Function: handleSportChange
  const handleSportChange = value => {
    setSport(value)
    setView('clean')
    setQuality(null)
  }

  return (
    <div className="fade-up" style={{ maxWidth: 1180 }}>
      <section style={headerStyle}>
        <div>
          <div style={sectionLabel}>Data quality</div>
          <h1 style={titleStyle}>Dataset health report</h1>
          <p style={subtitleStyle}>Inspect raw data, cleaned output, missing values, and sample rows.</p>
        </div>
        <div style={controlsStyle}>
          <SegmentedControl options={SPORT_OPTIONS} value={sport} onChange={handleSportChange} />
          <SegmentedControl options={VIEW_OPTIONS} value={view} onChange={setView} disabled={!quality || loading} />
        </div>
      </section>

      {loading && <LoadingState />}

      {!loading && error && (
        <ErrorState message={error} onRetry={() => setReloadKey(key => key + 1)} />
      )}

      {!loading && quality && (
        <>
          <section style={datasetBandStyle}>
            <div style={{ minWidth: 0 }}>
              <div style={sectionLabel}>Active dataset</div>
              <h2 style={datasetTitleStyle}>{quality.label}</h2>
              <p style={pathStyle}>{quality.data_path}</p>
            </div>
            <div style={datasetPillsStyle}>
              <span style={pillStyle}>{droppedCount} dropped</span>
              <span style={pillStyle}>{imputedCount} imputed</span>
              <span style={pillStyle}>{cleanShape[0]} clean rows</span>
            </div>
          </section>

          <section style={metricsGridStyle}>
            <MetricCard label={`${view} rows`} value={activeRows} />
            <MetricCard label={`${view} columns`} value={activeColumns} />
            <MetricCard label="Missing values" value={missingTotal} />
            <MetricCard label="Threshold rows" value={quality.clean.missing_value_threshold} />
          </section>

          <section className="quality-grid" style={twoColumnStyle}>
            <ListCard title="Dropped columns" items={quality.clean.dropped_columns} emptyText="No columns dropped" />
            <ListCard title="Imputed columns" items={quality.clean.imputed_columns} emptyText="No columns imputed" />
          </section>

          <section className="quality-grid" style={twoColumnStyle}>
            <TableCard
              title={view === 'clean' ? 'Missing values after cleaning' : 'Missing values before cleaning'}
              rows={missingRows}
              columns={[
                { key: 'column', label: 'Column' },
                { key: 'missing', label: 'Missing' },
              ]}
            />
            <TableCard
              title={view === 'clean' ? 'Clean data types' : 'Raw data types'}
              rows={dtypeRows}
              columns={[
                { key: 'column', label: 'Column' },
                { key: 'type', label: 'Type' },
              ]}
            />
          </section>

          <TableCard
            title={view === 'clean' ? 'Clean summary stats' : 'Raw summary stats'}
            rows={activeSummary || []}
            columns={buildColumns(activeSummary)}
            wide
          />

          <section className="quality-grid" style={twoColumnStyle}>
            <TableCard
              title={view === 'clean' ? `Clean preview (${quality.clean.data?.length || 0} rows from clean_data)` : 'Raw preview'}
              rows={activePreview || []}
              columns={buildColumns(activePreview)}
              wide
            />
            <TableCard
              title={view === 'clean' ? 'Raw comparison preview' : 'Clean comparison preview'}
              rows={view === 'clean' ? quality.check.preview : quality.clean.preview}
              columns={buildColumns(view === 'clean' ? quality.check.preview : quality.clean.preview)}
              wide
            />
          </section>
        </>
      )}
    </div>
  )
}

// Function: SegmentedControl
function SegmentedControl({ options, value, onChange, disabled = false }) {
  return (
    <div style={segmentedStyle}>
      {options.map(option => (
        <button
          key={option.value}
          type="button"
          disabled={disabled}
          onClick={() => onChange(option.value)}
          style={segmentButtonStyle(value === option.value, disabled)}
        >
          {option.label}
        </button>
      ))}
    </div>
  )
}

// Function: MetricCard
function MetricCard({ label, value }) {
  return (
    <article style={cardStyle}>
      <div style={labelStyle}>{label}</div>
      <div style={metricValueStyle}>{value}</div>
    </article>
  )
}

// Function: ListCard
function ListCard({ title, items, emptyText }) {
  return (
    <article style={cardStyle}>
      <div style={panelTitleStyle}>{title}</div>
      {items.length ? (
        <div style={chipWrapStyle}>
          {items.map(item => <span key={item} style={chipStyle}>{item}</span>)}
        </div>
      ) : (
        <div style={emptyInlineStyle}>{emptyText}</div>
      )}
    </article>
  )
}

// Function: LoadingState
function LoadingState() {
  return (
    <div style={metricsGridStyle}>
      {[0, 1, 2, 3].map(item => (
        <div key={item} style={cardStyle}>
          <div style={skeletonLineStyle(74)} />
          <div style={{ ...skeletonLineStyle(46), height: 30, marginTop: 14 }} />
        </div>
      ))}
    </div>
  )
}

// Function: ErrorState
function ErrorState({ message, onRetry }) {
  return (
    <div style={{ ...cardStyle, borderColor: 'rgba(248, 81, 73, 0.38)' }}>
      <div style={{ ...panelTitleStyle, color: 'var(--danger)' }}>Could not load quality report</div>
      <div style={{ color: 'var(--text2)', fontSize: 14, marginTop: 8, marginBottom: 16 }}>{message}</div>
      <button type="button" onClick={onRetry} style={primaryButtonStyle}>
        Retry
      </button>
    </div>
  )
}

// Function: TableCard
function TableCard({ title, rows, columns, wide = false }) {
  const visibleRows = rows.slice(0, 12)

  return (
    <article style={{ ...cardStyle, overflowX: 'auto' }}>
      <div style={panelTitleStyle}>{title}</div>
      {!rows.length ? (
        <div style={emptyInlineStyle}>No rows to show</div>
      ) : (
        <table style={{ width: '100%', minWidth: wide ? 720 : 360, borderCollapse: 'collapse', marginTop: 12 }}>
          <thead>
            <tr>
              {columns.map(column => (
                <th key={column.key} style={thStyle}>{column.label}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {visibleRows.map((row, index) => (
              <tr key={index}>
                {columns.map(column => (
                  <td key={column.key} style={tdStyle}>{formatCell(row[column.key])}</td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
      {rows.length > visibleRows.length && (
        <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 10 }}>
          Showing {visibleRows.length} of {rows.length} rows
        </div>
      )}
    </article>
  )
}

// Function: buildColumns
function buildColumns(rows) {
  if (!rows?.length) return []
  return Object.keys(rows[0]).slice(0, 10).map(key => ({
    key,
    label: key,
  }))
}

// Function: formatCell
function formatCell(value) {
  if (value === null || value === undefined || value === '') return '-'
  if (typeof value === 'number') return Number.isInteger(value) ? value : value.toFixed(3)
  return String(value)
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

const controlsStyle = {
  display: 'flex',
  flexWrap: 'wrap',
  gap: 10,
  justifyContent: 'flex-end',
}

const segmentedStyle = {
  display: 'flex',
  gap: 6,
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: 4,
}

// Function: segmentButtonStyle
const segmentButtonStyle = (active, disabled) => ({
  minHeight: 34,
  padding: '0 10px',
  borderRadius: 6,
  border: 'none',
  background: active ? 'rgba(230, 237, 243, 0.14)' : 'transparent',
  color: active ? 'var(--text)' : 'var(--muted)',
  fontWeight: 800,
  fontSize: 12,
  opacity: disabled ? 0.5 : 1,
})

const datasetBandStyle = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  gap: 16,
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1.25rem',
  marginBottom: '1rem',
  flexWrap: 'wrap',
}

const datasetTitleStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 30,
  lineHeight: 1,
  color: 'var(--text)',
}

const pathStyle = {
  color: 'var(--muted)',
  fontSize: 12,
  marginTop: 6,
  overflowWrap: 'anywhere',
}

const datasetPillsStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: 8,
  flexWrap: 'wrap',
}

const pillStyle = {
  minHeight: 28,
  display: 'inline-flex',
  alignItems: 'center',
  border: '1px solid rgba(255,255,255,0.10)',
  borderRadius: 999,
  padding: '0 10px',
  background: 'var(--surface)',
  color: 'var(--muted)',
  fontSize: 12,
  fontWeight: 800,
}

const cardStyle = {
  background: 'var(--card)',
  border: '1px solid rgba(255,255,255,0.09)',
  borderRadius: 8,
  padding: '1.25rem',
}

const metricsGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(160px, 1fr))',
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

const twoColumnStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
  gap: 16,
  marginBottom: '1rem',
}

const panelTitleStyle = {
  fontSize: 13,
  fontWeight: 800,
  color: 'var(--text)',
  textTransform: 'uppercase',
  letterSpacing: 1,
}

const chipWrapStyle = {
  display: 'flex',
  flexWrap: 'wrap',
  gap: 8,
  marginTop: 12,
}

const chipStyle = {
  border: '1px solid rgba(255,255,255,0.10)',
  borderRadius: 8,
  padding: '6px 8px',
  background: 'var(--surface)',
  color: 'var(--text)',
  fontSize: 12,
}

const emptyInlineStyle = {
  color: 'var(--muted)',
  fontSize: 13,
  marginTop: 12,
}

const thStyle = {
  ...labelStyle,
  textAlign: 'left',
  padding: '0.75rem',
  borderBottom: '1px solid rgba(255,255,255,0.09)',
  whiteSpace: 'nowrap',
}

const tdStyle = {
  padding: '0.75rem',
  borderBottom: '1px solid rgba(255,255,255,0.09)',
  color: 'var(--text)',
  fontSize: 13,
  maxWidth: 240,
  overflow: 'hidden',
  textOverflow: 'ellipsis',
  whiteSpace: 'nowrap',
}

const primaryButtonStyle = {
  minHeight: 40,
  padding: '0 14px',
  borderRadius: 8,
  border: '1px solid var(--accent)',
  background: 'var(--accent)',
  color: '#0a0c10',
  fontWeight: 800,
  fontSize: 13,
}

// Function: skeletonLineStyle
const skeletonLineStyle = width => ({
  width,
  maxWidth: '100%',
  height: 12,
  borderRadius: 999,
  background: 'linear-gradient(90deg, rgba(230,237,243,0.08), rgba(230,237,243,0.18), rgba(230,237,243,0.08))',
  animation: 'pulse 1.1s ease-in-out infinite',
})
