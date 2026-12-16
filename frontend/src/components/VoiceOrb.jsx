import { motion } from 'framer-motion';

export default function VoiceOrb({ state, onClick }) {
  // state: 'idle' | 'listening' | 'processing' | 'speaking'
  const isListening = state === 'listening';
  const isProcessing = state === 'processing';
  const isSpeaking = state === 'speaking';
  const active = isListening || isSpeaking || isProcessing;

  return (
    <div
      onClick={onClick}
      style={{
        position: 'relative',
        width: 'min(320px, 100%)',
        height: '260px',
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        cursor: 'pointer',
        userSelect: 'none',
      }}
    >
      {/* Outer ambient halo */}
      <motion.div
        animate={{
          scale: isListening ? [1, 1.12, 1] : isSpeaking ? [1, 1.08, 1] : [1, 1.03, 1],
          opacity: active ? [0.55, 0.85, 0.55] : 0.35,
        }}
        transition={{ repeat: Infinity, duration: isListening ? 1.4 : 3.2, ease: 'easeInOut' }}
        style={{
          position: 'absolute',
          width: '250px',
          height: '250px',
          borderRadius: '50%',
          background:
            'radial-gradient(circle, rgba(34, 211, 238, 0.25) 0%, rgba(168, 85, 247, 0.12) 55%, transparent 75%)',
          filter: 'blur(18px)',
          pointerEvents: 'none',
        }}
      />

      {/* Main glowing cyan sphere */}
      <motion.div
        whileHover={{ scale: 1.03 }}
        whileTap={{ scale: 0.97 }}
        animate={{
          scale: isListening ? [1, 1.04, 1] : [1, 1.015, 1],
        }}
        transition={{ repeat: Infinity, duration: isListening ? 1.2 : 3.5, ease: 'easeInOut' }}
        style={{
          position: 'relative',
          width: '230px',
          height: '230px',
          borderRadius: '50%',
          background:
            'radial-gradient(circle at 50% 45%, rgba(22, 26, 48, 0.85) 35%, rgba(34, 211, 238, 0.18) 85%, rgba(34, 211, 238, 0.45) 100%)',
          border: '1.5px solid rgba(34, 211, 238, 0.55)',
          boxShadow: active
            ? '0 0 65px rgba(34, 211, 238, 0.4), inset 0 0 42px rgba(34, 211, 238, 0.35)'
            : '0 0 40px rgba(34, 211, 238, 0.22), inset 0 0 32px rgba(34, 211, 238, 0.22)',
          overflow: 'hidden',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {/* Subtle rotating inner sheen */}
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ repeat: Infinity, duration: isProcessing ? 2 : 12, ease: 'linear' }}
          style={{
            position: 'absolute',
            inset: '-20%',
            background:
              'conic-gradient(from 0deg, transparent 0deg, rgba(34, 211, 238, 0.16) 90deg, transparent 180deg, rgba(168, 85, 247, 0.16) 270deg, transparent 360deg)',
            pointerEvents: 'none',
          }}
        />
      </motion.div>

      {/* Flowing React-Bits-style multi-wave acoustic ribbon passing through the orb */}
      <svg
        viewBox="0 0 320 120"
        style={{
          position: 'absolute',
          width: '320px',
          height: '120px',
          pointerEvents: 'none',
          overflow: 'visible',
        }}
      >
        <defs>
          <linearGradient id="waveCyan" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="rgba(34, 211, 238, 0)" />
            <stop offset="25%" stopColor="rgba(34, 211, 238, 0.85)" />
            <stop offset="50%" stopColor="rgba(168, 85, 247, 0.9)" />
            <stop offset="75%" stopColor="rgba(34, 211, 238, 0.85)" />
            <stop offset="100%" stopColor="rgba(34, 211, 238, 0)" />
          </linearGradient>
          <linearGradient id="waveViolet" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="rgba(168, 85, 247, 0)" />
            <stop offset="30%" stopColor="rgba(168, 85, 247, 0.75)" />
            <stop offset="70%" stopColor="rgba(34, 211, 238, 0.75)" />
            <stop offset="100%" stopColor="rgba(168, 85, 247, 0)" />
          </linearGradient>
        </defs>

        <motion.path
          fill="none"
          stroke="url(#waveCyan)"
          strokeWidth="2"
          animate={{
            d: active
              ? [
                  'M 0 60 Q 40 20, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 95, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 25, 80 60 T 160 60 T 240 60 T 320 60',
                ]
              : [
                  'M 0 60 Q 40 48, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 72, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 48, 80 60 T 160 60 T 240 60 T 320 60',
                ],
          }}
          transition={{
            repeat: Infinity,
            duration: isListening ? 0.9 : isSpeaking ? 1.1 : 2.8,
            ease: 'easeInOut',
          }}
        />

        <motion.path
          fill="none"
          stroke="url(#waveViolet)"
          strokeWidth="1.6"
          animate={{
            d: active
              ? [
                  'M 0 60 Q 50 95, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 25, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 95, 100 60 T 200 60 T 320 60',
                ]
              : [
                  'M 0 60 Q 50 70, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 50, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 70, 100 60 T 200 60 T 320 60',
                ],
          }}
          transition={{
            repeat: Infinity,
            duration: isListening ? 1.1 : isSpeaking ? 1.3 : 3.2,
            ease: 'easeInOut',
          }}
        />
      </svg>
    </div>
  );
}
