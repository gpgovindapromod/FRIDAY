import { useState } from 'react';
import { motion } from 'framer-motion';
import { Sparkles, ArrowRight } from 'lucide-react';
import AnimatedContent from './AnimatedContent';

export default function LandingPage({ capabilities, onLaunch }) {
  const [heroPrompt, setHeroPrompt] = useState('');

  return (
    <motion.main
      key="landing"
      initial={{ opacity: 0 }}
      animate={{ opacity: 1 }}
      exit={{ opacity: 0 }}
      transition={{ duration: 0.3 }}
      style={{ flex: 1, paddingBottom: '64px', maxWidth: '1120px', width: '100%', margin: '0 auto' }}
    >
      {/* Hero */}
      <section style={{ textAlign: 'center', paddingTop: '56px', paddingBottom: '72px' }}>
        <motion.div
          initial={{ opacity: 0, y: 14 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.45 }}
          style={{
            display: 'inline-flex',
            alignItems: 'center',
            gap: '8px',
            padding: '6px 14px',
            borderRadius: '999px',
            background: 'rgba(217, 119, 87, 0.12)',
            border: '1px solid rgba(217, 119, 87, 0.28)',
            color: '#d97757',
            fontSize: '0.78rem',
            marginBottom: '24px',
          }}
        >
          <Sparkles size={13} />
          <span>Voice &amp; Task Intelligence</span>
        </motion.div>

        <motion.h1
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, delay: 0.08 }}
          style={{
            fontFamily: "var(--sans)",
            fontSize: 'clamp(2.8rem, 6.5vw, 4.8rem)',
            fontWeight: 700,
            lineHeight: 1.06,
            letterSpacing: '-0.03em',
            maxWidth: '820px',
            margin: '0 auto 22px',
            color: '#f8fafc',
          }}
        >
          Your voice,{' '}
          <span
            style={{
              background: 'linear-gradient(90deg, #22d3ee 0%, #818cf8 100%)',
              WebkitBackgroundClip: 'text',
              WebkitTextFillColor: 'transparent',
            }}
          >
            your command center.
          </span>
        </motion.h1>

        <motion.p
          initial={{ opacity: 0, y: 16 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, delay: 0.16 }}
          style={{
            fontFamily: "'Inter', sans-serif",
            fontSize: '1.08rem',
            lineHeight: 1.65,
            color: '#a19e95',
            maxWidth: '580px',
            margin: '0 auto 36px',
          }}
        >
          FRIDAY is your personal AI voice assistant—combining natural speech
          interaction, live market &amp; weather data, and local productivity
          tools in one calm, focused interface.
        </motion.p>

        {/* Hero Prompt Bar */}
        <motion.form
          initial={{ opacity: 0, y: 18 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ duration: 0.55, delay: 0.24 }}
          onSubmit={(e) => {
            e.preventDefault();
            onLaunch(heroPrompt);
          }}
          style={{
            maxWidth: '620px',
            margin: '0 auto 24px',
            display: 'flex',
            alignItems: 'center',
            gap: '10px',
            background: '#161614',
            border: '1px solid rgba(244, 241, 234, 0.16)',
            borderRadius: '18px',
            padding: '8px 10px 8px 18px',
            boxShadow: '0 20px 60px rgba(0, 0, 0, 0.45)',
          }}
        >
          <Sparkles size={18} color="#d97757" />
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
              color: '#f4f1ea',
              fontSize: '0.95rem',
              fontFamily: "'Inter', sans-serif",
            }}
          />
          <button
            type="submit"
            style={{
              padding: '9px 16px',
              borderRadius: '12px',
              border: 'none',
              background: '#f4f1ea',
              color: '#0e0e0d',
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
      <section id="capabilities" style={{ paddingTop: '16px' }}>
        <p
          className="mono"
          style={{
            fontSize: '0.76rem',
            color: '#d97757',
            textTransform: 'uppercase',
            letterSpacing: '0.1em',
            marginBottom: '8px',
          }}
        >
          Capabilities
        </p>
        <h2
          style={{
            fontFamily: "'Instrument Serif', Georgia, serif",
            fontSize: 'clamp(2rem, 4vw, 3rem)',
            fontWeight: 400,
            marginBottom: '28px',
            color: '#f4f1ea',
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
            gridTemplateColumns: 'repeat(auto-fit, minmax(300px, 1fr))',
            gap: '18px',
          }}
        >
          {capabilities.slice(0, 6).map((cap) => (
            <motion.div
              key={cap.label}
              whileHover={{ y: -6, borderColor: 'rgba(217, 119, 87, 0.45)' }}
              onClick={() => onLaunch(cap.cmd)}
              style={{
                background:
                  'linear-gradient(180deg, rgba(28, 28, 25, 0.9) 0%, rgba(20, 20, 18, 0.95) 100%)',
                border: '1px solid rgba(244, 241, 234, 0.08)',
                borderRadius: '20px',
                padding: '26px',
                display: 'flex',
                flexDirection: 'column',
                gap: '12px',
                cursor: 'pointer',
              }}
            >
              <span
                className="mono"
                style={{ fontSize: '0.75rem', color: '#d97757', letterSpacing: '0.08em' }}
              >
                {cap.label}
              </span>
              <div style={{ fontSize: '1.05rem', fontWeight: 500, color: '#f4f1ea' }}>
                {cap.cmd}
              </div>
              <span
                className="mono"
                style={{ fontSize: '0.76rem', color: '#6e6c65', marginTop: 'auto' }}
              >
                Click to run in Voice Dashboard →
              </span>
            </motion.div>
          ))}
        </AnimatedContent>
      </section>
    </motion.main>
  );
}
