const linkStyle = { color: '#94a3b8', textDecoration: 'none' };

function FooterCol({ title, accent, children }) {
  return (
    <div>
      <div
        className="mono"
        style={{
          fontSize: '0.74rem',
          letterSpacing: '0.14em',
          textTransform: 'uppercase',
          color: accent,
          marginBottom: '14px',
        }}
      >
        {title}
      </div>
      <ul
        style={{
          listStyle: 'none',
          margin: 0,
          padding: 0,
          display: 'flex',
          flexDirection: 'column',
          gap: '10px',
          lineHeight: 1.4,
        }}
      >
        {children}
      </ul>
    </div>
  );
}

export default function Footer({ accent = '#64e8ff', onLaunch }) {
  return (
    <footer
      style={{
        marginTop: '72px',
        paddingTop: '40px',
        borderTop: '1px solid rgba(220, 230, 237, 0.1)',
        color: '#64748b',
        fontSize: '0.85rem',
      }}
    >
      <div
        style={{
          display: 'grid',
          gridTemplateColumns: 'repeat(auto-fit, minmax(min(180px, 100%), 1fr))',
          gap: '32px',
          alignItems: 'start',
        }}
      >
        <div>
          <div
            style={{
              fontFamily: 'var(--heading)',
              fontSize: '1.5rem',
              fontWeight: 700,
              letterSpacing: '0.06em',
              color: '#dce6ed',
              marginBottom: '10px',
            }}
          >
            FRIDAY
          </div>
          <p style={{ lineHeight: 1.6, color: '#94a3b8', margin: 0, maxWidth: '260px' }}>
            A voice and task assistant. Speak or type, and get answers, reminders and notes instantly.
          </p>
        </div>

        <FooterCol title="Modules" accent={accent}>
          {['Weather', 'Facts & Quotes', 'Stocks & Crypto', 'Notes & Tasks', 'Reminders'].map((t) => (
            <li key={t}>{t}</li>
          ))}
        </FooterCol>

        <FooterCol title="Try saying" accent={accent}>
          {[
            'What is the weather?',
            'Add task buy milk',
            'Remind me to stretch in 5 minutes',
            'Define serendipity',
          ].map((t) => (
            <li key={t}>
              <button
                onClick={() => onLaunch(t)}
                style={{
                  background: 'none',
                  border: 'none',
                  padding: 0,
                  color: '#94a3b8',
                  cursor: 'pointer',
                  font: 'inherit',
                  textAlign: 'left',
                }}
              >
                “{t}”
              </button>
            </li>
          ))}
        </FooterCol>

        <FooterCol title="Privacy" accent={accent}>
          <li>Notes and tasks stay in your browser.</li>
          <li>Location is used only for weather and never stored.</li>
          <li>No account or API key needed.</li>
        </FooterCol>

        <FooterCol title="Project" accent={accent}>
          <li>
            <a href="https://github.com/gpgovindapromod/FRIDAY" target="_blank" rel="noreferrer" style={linkStyle}>
              GitHub
            </a>
          </li>
          <li>
            <a href="https://github.com/gpgovindapromod/FRIDAY/issues" target="_blank" rel="noreferrer" style={linkStyle}>
              Report an issue
            </a>
          </li>
          <li>
            <a href="https://friday-eight-sigma.vercel.app/" target="_blank" rel="noreferrer" style={{ ...linkStyle, color: accent }}>
              Live Demo
            </a>
          </li>
        </FooterCol>
      </div>

      <div
        style={{
          marginTop: '36px',
          padding: '18px 0',
          borderTop: '1px solid rgba(220, 230, 237, 0.08)',
          display: 'flex',
          flexWrap: 'wrap',
          justifyContent: 'space-between',
          alignItems: 'center',
          gap: '10px 24px',
          fontSize: '0.78rem',
        }}
      >
        <span className="mono">© {new Date().getFullYear()} FRIDAY // VOICE &amp; TASK INTELLIGENCE</span>
        <span className="mono" style={{ opacity: 0.8 }}>
          Powered by Open-Meteo · Wikipedia · CoinGecko · ZenQuotes · Hacker News
        </span>
      </div>
    </footer>
  );
}
