import { motion } from 'framer-motion';

export default function MobileMenu({
  isOpen,
  onClose,
  themeMode,
  onToggleTheme,
  onGoHome,
  onGoCapabilities,
  onOpenVault,
  onOpenCockpit,
}) {
  return (
    <>
      <button
        onClick={onClose}
        className="mono"
        aria-expanded={isOpen}
        aria-label={isOpen ? 'Close menu' : 'Open menu'}
        style={{
          position: 'fixed',
          top: '14px',
          right: '14px',
          zIndex: 60,
          padding: '7px 14px',
          borderRadius: '999px',
          background: 'rgba(13, 15, 28, 0.85)',
          border: '1px solid var(--border-active)',
          color: 'var(--cyan)',
          fontSize: '0.76rem',
          cursor: 'pointer',
          backdropFilter: 'blur(12px)',
        }}
      >
        {isOpen ? 'Close' : 'Menu +'}
      </button>

      {isOpen && (
        <div
          role="dialog"
          aria-modal="true"
          aria-label="Navigation"
          style={{
            position: 'fixed',
            top: 0,
            right: 0,
            width: 'min(360px, 82vw)',
            height: '100dvh',
            borderLeft: '1px solid var(--border)',
            zIndex: 55,
            background: 'rgba(6, 9, 17, 0.96)',
            backdropFilter: 'blur(20px)',
            display: 'flex',
            flexDirection: 'column',
            justifyContent: 'space-between',
            padding: '84px 28px 36px',
            overflowY: 'auto',
          }}
        >
          <div className="mono" style={{ fontSize: '0.75rem', color: 'var(--cyan)', letterSpacing: '0.16em' }}>
            F.R.I.D.A.Y. // NAVIGATION
          </div>
          <div style={{ display: 'flex', flexDirection: 'column', gap: '18px' }}>
            {[
              { num: '01', label: 'Home', action: onGoHome },
              { num: '02', label: 'Capabilities', action: onGoCapabilities },
              { num: '03', label: 'Vault', action: onOpenVault },
              { num: '04', label: 'Voice Cockpit', action: onOpenCockpit },
              {
                num: '05',
                label: 'Theme: ' + (themeMode === 'autumn' ? 'Autumn' : 'Moody'),
                action: onToggleTheme,
              },
            ].map((item, idx) => (
              <motion.button
                key={item.num}
                initial={{ opacity: 0, y: 18 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.08 + idx * 0.05 }}
                whileHover={{ x: 8, color: 'var(--cyan)' }}
                onClick={item.action}
                style={{
                  background: 'none',
                  border: 'none',
                  textAlign: 'left',
                  fontFamily: 'var(--heading)',
                  fontSize: 'clamp(1.8rem, 6vw, 2.6rem)',
                  fontWeight: 700,
                  color: '#dce6ed',
                  cursor: 'pointer',
                  textTransform: 'uppercase',
                  display: 'flex',
                  alignItems: 'baseline',
                  gap: '14px',
                }}
              >
                <span className="mono" style={{ fontSize: '0.85rem', color: 'var(--cyan)' }}>{item.num}</span>
                <span>{item.label}</span>
              </motion.button>
            ))}
          </div>
          <div className="mono" style={{ display: 'flex', gap: '20px', fontSize: '0.82rem' }}>
            <a href="https://github.com/gpgovindapromod/FRIDAY" target="_blank" rel="noreferrer" style={{ color: '#94a3b8', textDecoration: 'none' }}>GitHub</a>
            <a href="https://friday-eight-sigma.vercel.app/" target="_blank" rel="noreferrer" style={{ color: 'var(--cyan)', textDecoration: 'none' }}>Live Demo</a>
          </div>
        </div>
      )}
    </>
  );
}
