import { useState } from 'react';
import { motion } from 'framer-motion';
import { Sparkles, ArrowRight } from 'lucide-react';
import AnimatedContent from './AnimatedContent';
import SpotlightCard from './SpotlightCard';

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

export default function LandingPage({ capabilities, onLaunch, accent = '#64e8ff' }) {
  const [heroPrompt, setHeroPrompt] = useState('');

  return (
    <motion.main
      key="landing"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.3 }}
      style={{
        position: 'relative',
        zIndex: 1,
        flex: 1,
        paddingBottom: '64px',
        maxWidth: '1120px',
        width: '100%',
        margin: '0 auto',
      }}
    >
      {/* Hero (adapted from Portfolio-main) */}
      <section style={{ paddingTop: '48px', paddingBottom: '64px' }}>
        <div
          style={{
            display: 'flex',
            flexWrap: 'wrap',
            alignItems: 'center',
            justifyContent: 'space-between',
            gap: '20px',
            marginBottom: '28px',
          }}
        >
          <motion.h1
            initial={{ opacity: 0, y: 18 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55 }}
            style={{
              fontFamily: "var(--heading)",
              fontSize: 'clamp(2.4rem, 10vw, 7.2rem)',
              fontWeight: 700,
              lineHeight: 0.92,
              letterSpacing: '0.04em',
              color: '#dce6ed',
              textShadow: '0 4px 24px rgba(2, 6, 12, 0.45)',
              display: 'inline-flex',
              cursor: 'default',
            }}
          >
            {'FRIDAY AI'.split('').map((char, i) => (
              <motion.span
                key={i}
                whileHover={{ y: -8, color: accent, textShadow: `0 0 28px ${accent}` }}
                transition={{ type: 'spring', stiffness: 420, damping: 18 }}
                style={{ display: 'inline-block' }}
              >
                {char}
              </motion.span>
            ))}
          </motion.h1>

          <motion.div
            initial={{ opacity: 0, y: 14 }}
            animate={{ opacity: 1, y: 0 }}
            transition={{ duration: 0.55, delay: 0.08 }}
            className="mono"
            style={{
              fontSize: 'clamp(0.85rem, 1.8vw, 1.15rem)',
              textTransform: 'uppercase',
              letterSpacing: '0.16em',
              lineHeight: 1.4,
              color: '#dce6ed',
            }}
          >
            <span style={{ display: 'block', fontWeight: 500, color: '#64e8ff' }}>
              VOICE &amp; TASK
            </span>
            <span style={{ display: 'block', opacity: 0.85 }}>INTELLIGENCE</span>
          </motion.div>
        </div>

        <motion.p
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, delay: 0.14 }}
          className="mono"
          style={{
            fontSize: 'clamp(0.9rem, 1.6vw, 1.05rem)',
            letterSpacing: '0.08em',
            textTransform: 'uppercase',
            color: '#94a3b8',
            marginBottom: '32px',
          }}
        >
          SPEAK NATURALLY. AUTOMATE EVERYTHING.
        </motion.p>

        {/* Hero Prompt Bar */}
        <motion.form
          className="hero-prompt-form"
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, delay: 0.24 }}
          onSubmit={(e) => {
            e.preventDefault();
            onLaunch(heroPrompt);
          }}
          style={{
            maxWidth: '100%',
            margin: '0 0 20px',
            display: 'flex',
            alignItems: 'center',
            gap: '10px',
            background: 'rgba(10, 15, 26, 0.85)',
            border: `1px solid ${accent}4d`,
            borderRadius: '16px',
            padding: '8px 10px 8px 18px',
            boxShadow: '0 20px 60px rgba(2, 6, 12, 0.55)',
            backdropFilter: 'blur(12px)',
          }}
        >
          <Sparkles size={18} color={accent} />
          <input
            type="text"
            value={heroPrompt}
            onChange={(e) => setHeroPrompt(e.target.value)}
            placeholder='Ask FRIDAY anything—e.g. "What is the weather?"'
            style={{
              flex: 1,
              minWidth: 0,
              background: 'transparent',
              border: 'none',
              outline: 'none',
              color: '#dce6ed',
              fontSize: '0.95rem',
              fontFamily: "var(--sans)",
            }}
          />
          <button
            type="submit"
            style={{
              padding: '9px 18px',
              borderRadius: '11px',
              border: 'none',
              background: accent,
              color: '#060911',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
              fontSize: '0.84rem',
              whiteSpace: 'nowrap',
              flexShrink: 0,
            }}
          >
            Ask FRIDAY <ArrowRight size={15} />
          </button>
        </motion.form>

        <div
          style={{
            display: 'flex',
            justifyContent: 'center',
            gap: '10px',
            flexWrap: 'wrap',
          }}
        >
          {['What time is it?', 'Tell me a fact', 'Give me a quote', 'Calculate 256 / 8'].map(
            (sample) => (
              <button
                key={sample}
                onClick={() => onLaunch(sample)}
                style={{
                  padding: '6px 14px',
                  borderRadius: '999px',
                  background: 'transparent',
                  border: '1px solid rgba(244, 241, 234, 0.16)',
                  color: '#a19e95',
                  fontSize: '0.8rem',
                  cursor: 'pointer',
                }}
              >
                {sample}
              </button>
            )
          )}
        </div>
      </section>

      {/* Capabilities Bento Grid */}
      <section id="capabilities" style={{ paddingTop: '24px' }}>
        <p
          className="mono"
          style={{
            fontSize: '0.76rem',
            color: '#64e8ff',
            textTransform: 'uppercase',
            letterSpacing: '0.14em',
            marginBottom: '8px',
          }}
        >
          // SYSTEM MODULES
        </p>
        <h2
          style={{
            fontFamily: "var(--heading)",
            fontSize: 'clamp(2rem, 4vw, 3rem)',
            fontWeight: 700,
            letterSpacing: '0.02em',
            textTransform: 'uppercase',
            marginBottom: '28px',
            color: '#dce6ed',
          }}
        >
          Built for clarity and speed.
        </h2>

        <AnimatedContent
          distance={40}
          direction="vertical"
          duration={0.65}
          ease="power3.out"
          blur={6}
          stagger={0.07}
          threshold={0.1}
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(min(260px, 100%), 1fr))',
            gap: '18px',
          }}
        >
          {capabilities.slice(0, 6).map((cap) => (
            <SpotlightCard
              key={cap.label}
              accent={accent}
              spotlightColor={`${accent}26`}
              onClick={() => onLaunch(cap.cmd)}
              style={{
                background: 'rgba(10, 15, 26, 0.78)',
                border: '1px solid rgba(220, 230, 237, 0.12)',
                borderRadius: '18px',
                padding: '26px',
                display: 'flex',
                flexDirection: 'column',
                gap: '12px',
                cursor: 'pointer',
                backdropFilter: 'blur(12px)',
              }}
            >
              <span
                className="mono"
                style={{ fontSize: '0.75rem', color: accent, letterSpacing: '0.1em' }}
              >
                {cap.label}
              </span>
              <div style={{ fontSize: '1.08rem', fontWeight: 500, color: '#dce6ed' }}>
                {cap.cmd}
              </div>
              <span
                className="mono"
                style={{ fontSize: '0.76rem', color: '#64748b', marginTop: 'auto' }}
              >
                RUN IN VOICE COCKPIT →
              </span>
            </SpotlightCard>
          ))}
        </AnimatedContent>
      </section>

      {/* Architecture & Telemetry Highlights */}
      <section style={{ paddingTop: '64px' }}>
        <AnimatedContent
          distance={30}
          direction="vertical"
          duration={0.6}
          stagger={0.08}
          threshold={0.1}
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(min(220px, 100%), 1fr))',
            gap: '16px',
          }}
        >
          {[
            { metric: 'WEB SPEECH', label: 'Browser-native voice input & TTS' },
            { metric: 'ZERO-KEY APIS', label: 'Open-Meteo, Wiki, HN, ZenQuotes' },
            { metric: 'LOCAL VAULT', label: 'Private per-user notes & tasks' },
          ].map((stat) => (
            <div
              key={stat.metric}
              style={{
                padding: '22px',
                borderRadius: '16px',
                background: 'rgba(10, 15, 26, 0.6)',
                border: '1px solid rgba(220, 230, 237, 0.1)',
              }}
            >
              <div
                style={{
                  fontFamily: 'var(--heading)',
                  fontSize: '1.45rem',
                  fontWeight: 700,
                  color: '#64e8ff',
                  letterSpacing: '0.04em',
                  marginBottom: '4px',
                }}
              >
                {stat.metric}
              </div>
              <div style={{ fontSize: '0.88rem', color: '#94a3b8' }}>{stat.label}</div>
            </div>
          ))}
        </AnimatedContent>
      </section>
      {/* How It Works */}
      <section style={{ paddingTop: '64px' }}>
        <p
          className="mono"
          style={{
            fontSize: '0.76rem',
            color: accent,
            textTransform: 'uppercase',
            letterSpacing: '0.14em',
            marginBottom: '8px',
          }}
        >
          // WORKFLOW
        </p>
        <h2
          style={{
            fontFamily: 'var(--heading)',
            fontSize: 'clamp(1.8rem, 3.5vw, 2.6rem)',
            fontWeight: 700,
            textTransform: 'uppercase',
            marginBottom: '24px',
            color: '#dce6ed',
          }}
        >
          How FRIDAY Works
        </h2>
        <div
          style={{
            display: 'grid',
            gridTemplateColumns: 'repeat(auto-fit, minmax(min(240px, 100%), 1fr))',
            gap: '16px',
          }}
        >
          {[
            { step: '01', title: 'Speak or Type', desc: 'Use the Web Speech API orb or type any natural-language command.' },
            { step: '02', title: 'Intent Routing', desc: 'Flask REST API matches intents, timezone, and browser geolocation.' },
            { step: '03', title: 'Instant Action', desc: 'Get spoken replies, live data, or local notes & reminders.' },
          ].map((item) => (
            <div
              key={item.step}
              style={{
                padding: '22px',
                borderRadius: '16px',
                background: 'rgba(10, 15, 26, 0.65)',
                border: '1px solid rgba(220, 230, 237, 0.1)',
              }}
            >
              <div className="mono" style={{ fontSize: '0.78rem', color: accent, marginBottom: '6px' }}>
                STEP {item.step}
              </div>
              <div style={{ fontSize: '1.05rem', fontWeight: 600, color: '#dce6ed', marginBottom: '6px' }}>
                {item.title}
              </div>
              <div style={{ fontSize: '0.88rem', color: '#94a3b8', lineHeight: 1.55 }}>
                {item.desc}
              </div>
            </div>
          ))}
        </div>
      </section>

      {/* Footer */}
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
          {/* Brand */}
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

          {/* Modules */}
          <FooterCol title="Modules" accent={accent}>
            {['Weather', 'Facts & Quotes', 'Stocks & Crypto', 'Notes & Tasks', 'Reminders'].map((t) => (
              <li key={t}>{t}</li>
            ))}
          </FooterCol>

          {/* Try saying */}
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

          {/* Privacy */}
          <FooterCol title="Privacy" accent={accent}>
            <li>Notes and tasks stay in your browser.</li>
            <li>Location is used only for weather and never stored.</li>
            <li>No account or API key needed.</li>
          </FooterCol>

          {/* Links */}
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

        {/* Bottom bar */}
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
    </motion.main>
  );
}
