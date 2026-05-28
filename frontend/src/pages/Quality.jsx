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

  // Function: handleSportChange
  const handleSportChange = value => {
    setSport(value)
    setView('clean')
    setQuality(null)
  }

  return (
    <div className="fade-up">
      <div style={{ marginBottom: '2rem' }}>
        <h1 style={titleStyle}>QUALITY</h1>
        <p style={{ color: 'var(--muted)', fontSize: 14 }}>
          Dataset checks and cleaning output
        </p>
      </div>

      <div style={{ ...cardStyle, marginBottom: '1.5rem' }}>
        <div style={sectionHeaderStyle}>Sport</div>
        <div style={segmentedStyle}>
          {SPORT_OPTIONS.map(option => (
            <button
              key={option.value}
              type="button"
              onClick={() => handleSportChange(option.value)}
              style={segmentButtonStyle(sport === option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {loading && (
        <LoadingState />
      )}

      {!loading && error && (
        <ErrorState message={error} onRetry={() => setReloadKey(key => key + 1)} />
      )}

      {!loading && quality && (
        <>
          <div style={insightBandStyle}>
            <div>
              <div style={sectionHeaderStyle}>Active dataset</div>
              <div style={{ color: 'var(--text)', fontSize: 15, fontWeight: 700 }}>{quality.label}</div>
              <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 3 }}>{quality.data_path}</div>
            </div>
            <div style={compactStatsStyle}>
              <span>{droppedCount} dropped</span>
              <span>{imputedCount} imputed</span>
              <span>{cleanShape[0]} clean rows</span>
            </div>
          </div>

          <div style={{ ...cardStyle, marginBottom: '1.5rem' }}>
            <div style={sectionHeaderStyle}>View</div>
            <div style={segmentedStyle}>
              {VIEW_OPTIONS.map(option => (
                <button
                  key={option.value}
                  type="button"
                  onClick={() => setView(option.value)}
                  style={segmentButtonStyle(view === option.value)}
                >
                  {option.label}
                </button>
              ))}
            </div>
          </div>

          <div style={metricsGridStyle}>
            <MetricCard label={`${view} rows`} value={activeRows} color="var(--accent)" />
            <MetricCard label={`${view} columns`} value={activeColumns} color="var(--accent2)" />
            <MetricCard label="Clean rows" value={cleanShape[0]} color="var(--accent)" />
            <MetricCard label="Clean columns" value={cleanShape[1]} color="var(--accent2)" />
            <MetricCard label="Threshold rows" value={quality.clean.missing_value_threshold} color="var(--muted)" />
          </div>

          <div style={twoColumnStyle}>
            <ListCard title="Dropped columns" items={quality.clean.dropped_columns} emptyText="No columns dropped" />
            <ListCard title="Imputed columns" items={quality.clean.imputed_columns} emptyText="No columns imputed" />
          </div>

          <div style={twoColumnStyle}>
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
          </div>

          <TableCard
            title={view === 'clean' ? 'Clean summary stats' : 'Raw summary stats'}
            rows={activeSummary || []}
            columns={buildColumns(activeSummary)}
            wide
          />

          <div style={twoColumnStyle}>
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
          </div>
        </>
      )}
    </div>
  )
}

// Function: MetricCard
function MetricCard({ label, value, color }) {
  return (
    <div style={cardStyle}>
      <div style={labelStyle}>{label}</div>
      <div style={{ fontSize: 28, fontFamily: 'var(--font-display)', color, letterSpacing: 1 }}>
        {value}
      </div>
    </div>
  )
}

// Function: ListCard
function ListCard({ title, items, emptyText }) {
  return (
    <div style={cardStyle}>
      <div style={sectionHeaderStyle}>{title}</div>
      {items.length ? (
        <div style={chipWrapStyle}>
          {items.map(item => <span key={item} style={chipStyle}>{item}</span>)}
        </div>
      ) : (
        <div style={{ color: 'var(--muted)', fontSize: 13 }}>{emptyText}</div>
      )}
    </div>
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
      <div style={{ ...sectionHeaderStyle, color: 'var(--danger)' }}>Could not load quality report</div>
      <div style={{ color: 'var(--text2)', fontSize: 14, marginBottom: 16 }}>{message}</div>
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
    <div style={{ ...cardStyle, marginTop: '1.5rem', overflowX: 'auto' }}>
      <div style={sectionHeaderStyle}>{title}</div>
      {!rows.length ? (
        <div style={{ color: 'var(--muted)', fontSize: 13 }}>No rows to show</div>
      ) : (
      <table style={{ width: '100%', minWidth: wide ? 720 : 360, borderCollapse: 'collapse' }}>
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
    </div>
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
  if (value === null || value === undefined || value === '') return '—'
  if (typeof value === 'number') return Number.isInteger(value) ? value : value.toFixed(3)
  return String(value)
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
  borderRadius: 8,
  padding: '1.25rem',
}

const insightBandStyle = {
  display: 'flex',
  alignItems: 'center',
  justifyContent: 'space-between',
  gap: 16,
  background: 'linear-gradient(180deg, rgba(230, 237, 243, 0.07), rgba(230, 237, 243, 0.03))',
  border: '1px solid var(--border)',
  borderRadius: 8,
  padding: '1.25rem',
  marginBottom: '1.5rem',
  flexWrap: 'wrap',
}

const compactStatsStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: 8,
  color: 'var(--text2)',
  fontSize: 12,
  fontWeight: 700,
  textTransform: 'uppercase',
  letterSpacing: 1,
  flexWrap: 'wrap',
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

const segmentedStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(2, minmax(0, 180px))',
  gap: 8,
  maxWidth: 380,
}

// Function: segmentButtonStyle
const segmentButtonStyle = active => ({
  minHeight: 42,
  padding: '9px 12px',
  borderRadius: 8,
  border: `1px solid ${active ? 'var(--accent)' : 'var(--border)'}`,
  background: active ? 'rgba(230, 237, 243, 0.12)' : 'var(--surface)',
  color: active ? 'var(--accent)' : 'var(--text)',
  fontWeight: 700,
  fontSize: 13,
})

const primaryButtonStyle = {
  minHeight: 40,
  padding: '9px 14px',
  borderRadius: 8,
  border: '1px solid var(--accent)',
  background: 'var(--accent)',
  color: '#0a0c10',
  fontWeight: 800,
  fontSize: 13,
}

const metricsGridStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(150px, 1fr))',
  gap: 16,
  marginBottom: '1.5rem',
}

const twoColumnStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(320px, 1fr))',
  gap: 16,
  marginBottom: '1.5rem',
}

const chipWrapStyle = {
  display: 'flex',
  flexWrap: 'wrap',
  gap: 8,
}

const chipStyle = {
  border: '1px solid var(--border2)',
  borderRadius: 8,
  padding: '6px 8px',
  background: 'var(--surface)',
  color: 'var(--text)',
  fontSize: 12,
}

const thStyle = {
  ...labelStyle,
  textAlign: 'left',
  padding: '0.75rem',
  borderBottom: '1px solid var(--border)',
  whiteSpace: 'nowrap',
}

const tdStyle = {
  padding: '0.75rem',
  borderBottom: '1px solid var(--border)',
  color: 'var(--text)',
  fontSize: 13,
  maxWidth: 240,
  overflow: 'hidden',
  textOverflow: 'ellipsis',
  whiteSpace: 'nowrap',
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
