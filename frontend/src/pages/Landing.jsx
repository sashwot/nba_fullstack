import { Link } from 'react-router-dom'

const heroImageUrl = 'https://images.unsplash.com/photo-1546519638-68e109498ffc?auto=format&fit=crop&w=1800&q=80'

// Function: Landing
export default function Landing() {
  const hasToken = Boolean(localStorage.getItem('token'))
  const appLink = hasToken ? '/dashboard' : '/login'

  return (
    <main style={pageStyle}>
      <section style={{ ...heroStyle, backgroundImage: `linear-gradient(90deg, rgba(10,12,16,0.92), rgba(10,12,16,0.58), rgba(10,12,16,0.24)), url(${heroImageUrl})` }}>
        <nav style={navStyle}>
          <Link to="/" style={brandStyle}>Jashnix</Link>
          <div style={navActionsStyle}>
            <Link to="/login" style={ghostLinkStyle}>Sign in</Link>
            <Link to="/register" style={solidLinkStyle}>Create account</Link>
          </div>
        </nav>

        <div style={heroContentStyle}>
          <p style={eyebrowStyle}>Sports prediction workspace</p>
          <h1 style={headlineStyle}>Jashnix</h1>
          <p style={introStyle}>
            Jashnix turns NBA and college football data into clear game predictions,
            confidence scores, model checks, and matchup history for sharper decisions.
          </p>
          <div style={ctaRowStyle}>
            <Link to={appLink} style={primaryCtaStyle}>{hasToken ? 'Open dashboard' : 'Start predicting'}</Link>
            <Link to="/accuracy" style={secondaryCtaStyle}>View model accuracy</Link>
          </div>
        </div>
      </section>

      <section style={summaryBandStyle}>
        {summaryItems.map(item => (
          <article key={item.label} style={summaryItemStyle}>
            <span style={summaryValueStyle}>{item.value}</span>
            <span style={summaryLabelStyle}>{item.label}</span>
          </article>
        ))}
      </section>
    </main>
  )
}

const summaryItems = [
  { value: 'NBA', label: 'Cleaned, transformed, and audited basketball data' },
  { value: 'CFB', label: 'College football predictions from the same workflow' },
  { value: 'Confidence', label: 'Filtered picks with accuracy and calibration context' },
]

const pageStyle = {
  minHeight: '100vh',
  background: 'var(--bg)',
  color: 'var(--text)',
}

const heroStyle = {
  minHeight: '88vh',
  display: 'grid',
  gridTemplateRows: 'auto 1fr',
  backgroundSize: 'cover',
  backgroundPosition: 'center',
  position: 'relative',
}

const navStyle = {
  display: 'flex',
  justifyContent: 'space-between',
  alignItems: 'center',
  gap: 16,
  padding: '22px clamp(18px, 5vw, 72px)',
}

const brandStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 34,
  letterSpacing: 1,
  color: 'var(--accent)',
}

const navActionsStyle = {
  display: 'flex',
  alignItems: 'center',
  gap: 10,
  flexWrap: 'wrap',
  justifyContent: 'flex-end',
}

const ghostLinkStyle = {
  padding: '9px 13px',
  border: '1px solid rgba(255,255,255,0.22)',
  borderRadius: 8,
  color: 'var(--text)',
  fontSize: 14,
}

const solidLinkStyle = {
  padding: '10px 14px',
  borderRadius: 8,
  background: 'var(--accent)',
  color: '#05070a',
  fontSize: 14,
  fontWeight: 700,
}

const heroContentStyle = {
  width: 'min(720px, calc(100% - 36px))',
  alignSelf: 'center',
  marginLeft: 'clamp(18px, 7vw, 96px)',
  paddingBottom: '8vh',
}

const eyebrowStyle = {
  fontSize: 12,
  textTransform: 'uppercase',
  letterSpacing: 2,
  color: 'rgba(230,237,243,0.74)',
  marginBottom: 12,
}

const headlineStyle = {
  fontFamily: 'var(--font-display)',
  fontSize: 'clamp(72px, 12vw, 148px)',
  lineHeight: 0.9,
  letterSpacing: 0,
  color: 'var(--accent)',
  marginBottom: 20,
}

const introStyle = {
  maxWidth: 620,
  fontSize: 18,
  lineHeight: 1.65,
  color: 'rgba(230,237,243,0.82)',
  marginBottom: 28,
}

const ctaRowStyle = {
  display: 'flex',
  gap: 12,
  flexWrap: 'wrap',
}

const primaryCtaStyle = {
  padding: '13px 18px',
  borderRadius: 8,
  background: 'var(--accent)',
  color: '#05070a',
  fontWeight: 800,
}

const secondaryCtaStyle = {
  padding: '12px 17px',
  borderRadius: 8,
  border: '1px solid rgba(255,255,255,0.24)',
  color: 'var(--text)',
  background: 'rgba(10,12,16,0.38)',
}

const summaryBandStyle = {
  display: 'grid',
  gridTemplateColumns: 'repeat(auto-fit, minmax(210px, 1fr))',
  gap: 1,
  background: 'var(--border)',
}

const summaryItemStyle = {
  minHeight: 118,
  padding: '24px clamp(18px, 4vw, 42px)',
  background: 'var(--surface)',
}

const summaryValueStyle = {
  display: 'block',
  fontFamily: 'var(--font-display)',
  fontSize: 32,
  color: 'var(--accent)',
  letterSpacing: 1,
  marginBottom: 4,
}

const summaryLabelStyle = {
  display: 'block',
  color: 'var(--muted)',
  fontSize: 14,
  lineHeight: 1.5,
}
