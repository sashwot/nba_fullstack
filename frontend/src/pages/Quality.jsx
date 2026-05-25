import { useEffect, useMemo, useState } from 'react'
import toast from 'react-hot-toast'
import { getDataQuality } from '../api/client'

const SPORT_OPTIONS = [
  { value: 'nba', label: 'NBA' },
  { value: 'college-football', label: 'College Football' },
]

export default function Quality() {
  const [sport, setSport] = useState('nba')
  const [quality, setQuality] = useState(null)
  const [loading, setLoading] = useState(false)

  useEffect(() => {
    let active = true
    setLoading(true)
    getDataQuality(sport)
      .then(({ data }) => {
        if (active) setQuality(data)
      })
      .catch(err => {
        if (active) toast.error(err.response?.data?.detail || 'Could not load data quality')
      })
      .finally(() => {
        if (active) setLoading(false)
      })

    return () => {
      active = false
    }
  }, [sport])

  const missingRows = useMemo(() => {
    if (!quality) return []
    return Object.entries(quality.clean.missing_values_after)
      .map(([column, missing]) => ({ column, missing }))
      .sort((a, b) => b.missing - a.missing)
  }, [quality])

  const dtypeRows = useMemo(() => {
    if (!quality) return []
    return Object.entries(quality.clean.data_types)
      .map(([column, type]) => ({ column, type }))
  }, [quality])

  const shape = quality?.check?.shape || [0, 0]
  const cleanShape = quality?.clean?.cleaned_shape || [0, 0]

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
              onClick={() => setSport(option.value)}
              style={segmentButtonStyle(sport === option.value)}
            >
              {option.label}
            </button>
          ))}
        </div>
      </div>

      {loading && (
        <div style={cardStyle}>
          <div style={{ color: 'var(--muted)', fontSize: 14 }}>Loading quality report...</div>
        </div>
      )}

      {!loading && quality && (
        <>
          <div style={metricsGridStyle}>
            <MetricCard label="Rows" value={shape[0]} color="var(--accent)" />
            <MetricCard label="Columns" value={shape[1]} color="var(--success)" />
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
              title="Missing values after cleaning"
              rows={missingRows}
              columns={[
                { key: 'column', label: 'Column' },
                { key: 'missing', label: 'Missing' },
              ]}
            />
            <TableCard
              title="Clean data types"
              rows={dtypeRows}
              columns={[
                { key: 'column', label: 'Column' },
                { key: 'type', label: 'Type' },
              ]}
            />
          </div>

          <TableCard
            title="Clean summary stats"
            rows={quality.clean.summary}
            columns={buildColumns(quality.clean.summary)}
            wide
          />

          <div style={twoColumnStyle}>
            <TableCard
              title="Original preview"
              rows={quality.check.preview}
              columns={buildColumns(quality.check.preview)}
              wide
            />
            <TableCard
              title={`Clean preview (${quality.clean.data?.length || 0} rows from clean_data)`}
              rows={quality.clean.preview}
              columns={buildColumns(quality.clean.preview)}
              wide
            />
          </div>
        </>
      )}
    </div>
  )
}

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

function TableCard({ title, rows, columns, wide = false }) {
  const visibleRows = rows.slice(0, 12)

  return (
    <div style={{ ...cardStyle, marginTop: '1.5rem', overflowX: 'auto' }}>
      <div style={sectionHeaderStyle}>{title}</div>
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
      {rows.length > visibleRows.length && (
        <div style={{ color: 'var(--muted)', fontSize: 12, marginTop: 10 }}>
          Showing {visibleRows.length} of {rows.length} rows
        </div>
      )}
    </div>
  )
}

function buildColumns(rows) {
  if (!rows?.length) return []
  return Object.keys(rows[0]).slice(0, 10).map(key => ({
    key,
    label: key,
  }))
}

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
}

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
