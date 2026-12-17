import { motion } from 'framer-motion';

const PARTICLES = [0, 1, 2, 3, 4, 5];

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
      {/* Expanding sonar pulse rings when active */}
      {(isListening || isSpeaking) &&
        [0, 1, 2].map((ring) => (
          <motion.div
            key={ring}
            initial={{ scale: 0.78, opacity: 0.6 }}
            animate={{ scale: 1.45, opacity: 0 }}
            transition={{
              repeat: Infinity,
              duration: isListening ? 1.6 : 1.3,
              delay: ring * 0.45,
              ease: 'easeOut',
            }}
            style={{
              position: 'absolute',
              width: '210px',
              height: '210px',
              borderRadius: '50%',
              border: '1.5px solid var(--cyan)',
              pointerEvents: 'none',
            }}
          />
        ))}

      {/* Outer ambient halo */}
      <motion.div
        animate={{
          scale: isListening ? [1, 1.14, 1] : isSpeaking ? [1, 1.1, 1] : [1, 1.04, 1],
          opacity: active ? [0.55, 0.9, 0.55] : 0.35,
        }}
        transition={{ repeat: Infinity, duration: isListening ? 1.4 : 3.2, ease: 'easeInOut' }}
        style={{
          position: 'absolute',
          width: '250px',
          height: '250px',
          borderRadius: '50%',
          background:
            'radial-gradient(circle, var(--cyan-glow) 0%, rgba(129, 140, 248, 0.14) 55%, transparent 75%)',
          filter: 'blur(18px)',
          pointerEvents: 'none',
        }}
      />

      {/* Counter-rotating orbital dashed ring */}
      <motion.div
        animate={{ rotate: isProcessing ? -360 : 360 }}
        transition={{
          repeat: Infinity,
          duration: isProcessing ? 2.4 : 18,
          ease: 'linear',
        }}
        style={{
          position: 'absolute',
          width: '254px',
          height: '254px',
          borderRadius: '50%',
          border: '1px dashed var(--border-active)',
          opacity: active ? 0.85 : 0.35,
          pointerEvents: 'none',
        }}
      />

      {/* Orbiting energy particles */}
      {PARTICLES.map((p) => (
        <motion.div
          key={p}
          animate={{ rotate: 360 }}
          transition={{
            repeat: Infinity,
            duration: isProcessing ? 2.2 : 8 + p * 1.4,
            ease: 'linear',
          }}
          style={{
            position: 'absolute',
            width: `${235 + (p % 3) * 14}px`,
            height: `${235 + (p % 3) * 14}px`,
            pointerEvents: 'none',
          }}
        >
          <span
            style={{
              position: 'absolute',
              top: 0,
              left: '50%',
              width: active ? '5px' : '3px',
              height: active ? '5px' : '3px',
              borderRadius: '50%',
              background: p % 2 === 0 ? 'var(--cyan)' : 'var(--indigo)',
              boxShadow: '0 0 8px var(--cyan)',
              opacity: active ? 0.9 : 0.45,
            }}
          />
        </motion.div>
      ))}

      {/* Main glowing sphere */}
      <motion.div
        whileHover={{ scale: 1.04 }}
        whileTap={{ scale: 0.96 }}
        animate={{
          scale: isListening ? [1, 1.05, 1] : [1, 1.015, 1],
        }}
        transition={{ repeat: Infinity, duration: isListening ? 1.2 : 3.5, ease: 'easeInOut' }}
        style={{
          position: 'relative',
          width: '226px',
          height: '226px',
          borderRadius: '50%',
          background:
            'radial-gradient(circle at 50% 45%, rgba(13, 15, 28, 0.88) 35%, var(--cyan-glow) 88%, var(--border-active) 100%)',
          border: '1.5px solid var(--border-active)',
          boxShadow: active
            ? '0 0 65px var(--cyan-glow), inset 0 0 42px var(--cyan-glow)'
            : '0 0 40px var(--cyan-glow), inset 0 0 32px var(--cyan-glow)',
          overflow: 'hidden',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        {/* Rotating inner conic sheen */}
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ repeat: Infinity, duration: isProcessing ? 1.8 : 10, ease: 'linear' }}
          style={{
            position: 'absolute',
            inset: '-20%',
            background:
              'conic-gradient(from 0deg, transparent 0deg, var(--cyan-glow) 90deg, transparent 180deg, rgba(129, 140, 248, 0.18) 270deg, transparent 360deg)',
            pointerEvents: 'none',
          }}
        />
      </motion.div>

      {/* Flowing multi-wave acoustic ribbon */}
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
            <stop offset="0%" stopColor="transparent" />
            <stop offset="25%" stopColor="var(--cyan)" />
            <stop offset="50%" stopColor="var(--indigo)" />
            <stop offset="75%" stopColor="var(--cyan)" />
            <stop offset="100%" stopColor="transparent" />
          </linearGradient>
          <linearGradient id="waveViolet" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="transparent" />
            <stop offset="30%" stopColor="var(--indigo)" />
            <stop offset="70%" stopColor="var(--cyan)" />
            <stop offset="100%" stopColor="transparent" />
          </linearGradient>
        </defs>

        <motion.path
          fill="none"
          stroke="url(#waveCyan)"
          strokeWidth="2.2"
          animate={{
            d: active
              ? [
                  'M 0 60 Q 40 16, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 100, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 20, 80 60 T 160 60 T 240 60 T 320 60',
                ]
              : [
                  'M 0 60 Q 40 48, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 72, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 48, 80 60 T 160 60 T 240 60 T 320 60',
                ],
          }}
          transition={{
            repeat: Infinity,
            duration: isListening ? 0.85 : isSpeaking ? 1.05 : 2.8,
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
                  'M 0 60 Q 50 98, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 22, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 98, 100 60 T 200 60 T 320 60',
                ]
              : [
                  'M 0 60 Q 50 70, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 50, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 70, 100 60 T 200 60 T 320 60',
                ],
          }}
          transition={{
            repeat: Infinity,
            duration: isListening ? 1.05 : isSpeaking ? 1.25 : 3.2,
            ease: 'easeInOut',
          }}
        />
      </svg>
    </div>
  );
}
