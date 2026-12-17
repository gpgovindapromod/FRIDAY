import { useEffect, useRef } from 'react';
import { motion } from 'framer-motion';

export default function VoiceOrb({ state, audioLevel = 0, levelRef = null, size = 'md', onClick }) {
  const isListening = state === 'listening';
  const isProcessing = state === 'processing' || state === 'transcribing';
  const isSpeaking = state === 'speaking';
  const active = isListening || isSpeaking || isProcessing;

  const sphereWrapRef = useRef(null);
  const haloWrapRef = useRef(null);

  useEffect(() => {
    let rafId = 0;
    const tick = () => {
      const raw = levelRef ? Number(levelRef.current || 0) : Number(audioLevel || 0);
      const amp = Math.max(0, Math.min(1, raw));
      if (sphereWrapRef.current) {
        const scale = isListening || isSpeaking ? 1 + amp * 0.14 : 1;
        sphereWrapRef.current.style.transform = `scale(${scale.toFixed(3)})`;
      }
      if (haloWrapRef.current) {
        const haloScale = isListening || isSpeaking ? 1 + amp * 0.24 : 1;
        haloWrapRef.current.style.transform = `scale(${haloScale.toFixed(3)})`;
      }
      if (levelRef && (isListening || isSpeaking)) {
        rafId = window.requestAnimationFrame(tick);
      }
    };
    tick();
    return () => {
      if (rafId) window.cancelAnimationFrame(rafId);
    };
  }, [audioLevel, levelRef, isListening, isSpeaking]);

  const boxDim = size === 'lg' ? 270 : 230;
  const haloDim = size === 'lg' ? 310 : 250;
  const wrapWidth = size === 'lg' ? 'min(360px, 100%)' : 'min(320px, 100%)';
  const wrapHeight = size === 'lg' ? '300px' : '260px';

  return (
    <div
      onClick={onClick}
      style={{
        position: 'relative',
        width: wrapWidth,
        height: wrapHeight,
        display: 'flex',
        alignItems: 'center',
        justifyContent: 'center',
        cursor: 'pointer',
        userSelect: 'none',
      }}
    >
      {/* GPU-driven ambient halo */}
      <div
        ref={haloWrapRef}
        style={{
          position: 'absolute',
          width: `${haloDim}px`,
          height: `${haloDim}px`,
          borderRadius: '50%',
          transition: 'transform 75ms ease-out',
          background: isProcessing
            ? 'radial-gradient(circle, rgba(168, 85, 247, 0.36) 0%, rgba(34, 211, 238, 0.15) 55%, transparent 75%)'
            : isSpeaking
            ? 'radial-gradient(circle, rgba(56, 189, 248, 0.38) 0%, rgba(34, 211, 238, 0.18) 55%, transparent 75%)'
            : isListening
            ? 'radial-gradient(circle, rgba(34, 211, 238, 0.34) 0%, rgba(168, 85, 247, 0.14) 55%, transparent 75%)'
            : 'radial-gradient(circle, rgba(34, 211, 238, 0.18) 0%, transparent 70%)',
          filter: 'blur(20px)',
          pointerEvents: 'none',
        }}
      />

      {/* Main glowing sphere */}
      <div
        ref={sphereWrapRef}
        style={{
          position: 'relative',
          width: `${boxDim}px`,
          height: `${boxDim}px`,
          borderRadius: '50%',
          transition: 'transform 60ms ease-out, box-shadow 200ms ease',
          background:
            'radial-gradient(circle at 50% 45%, rgba(20, 24, 46, 0.88) 35%, rgba(34, 211, 238, 0.18) 85%, rgba(34, 211, 238, 0.45) 100%)',
          border: `1.5px solid ${
            isProcessing
              ? 'rgba(168, 85, 247, 0.7)'
              : isSpeaking
              ? 'rgba(56, 189, 248, 0.8)'
              : 'rgba(34, 211, 238, 0.58)'
          }`,
          boxShadow: active
            ? '0 0 70px rgba(34, 211, 238, 0.42), inset 0 0 44px rgba(34, 211, 238, 0.35)'
            : '0 0 36px rgba(34, 211, 238, 0.2), inset 0 0 28px rgba(34, 211, 238, 0.2)',
          overflow: 'hidden',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'center',
        }}
      >
        <motion.div
          animate={{ rotate: 360 }}
          transition={{ repeat: Infinity, duration: isProcessing ? 1.8 : isSpeaking ? 4.5 : 12, ease: 'linear' }}
          style={{
            position: 'absolute',
            inset: '-20%',
            background:
              'conic-gradient(from 0deg, transparent 0deg, rgba(34, 211, 238, 0.18) 90deg, transparent 180deg, rgba(168, 85, 247, 0.18) 270deg, transparent 360deg)',
            pointerEvents: 'none',
          }}
        />
      </div>

      {/* Acoustic wave ribbon */}
      <svg
        viewBox="0 0 320 120"
        style={{
          position: 'absolute',
          width: size === 'lg' ? '360px' : '320px',
          height: '120px',
          pointerEvents: 'none',
          overflow: 'visible',
        }}
      >
        <defs>
          <linearGradient id="waveCyan" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="rgba(34, 211, 238, 0)" />
            <stop offset="25%" stopColor="rgba(34, 211, 238, 0.9)" />
            <stop offset="50%" stopColor="rgba(168, 85, 247, 0.95)" />
            <stop offset="75%" stopColor="rgba(34, 211, 238, 0.9)" />
            <stop offset="100%" stopColor="rgba(34, 211, 238, 0)" />
          </linearGradient>
          <linearGradient id="waveViolet" x1="0%" y1="0%" x2="100%" y2="0%">
            <stop offset="0%" stopColor="rgba(168, 85, 247, 0)" />
            <stop offset="30%" stopColor="rgba(168, 85, 247, 0.78)" />
            <stop offset="70%" stopColor="rgba(34, 211, 238, 0.78)" />
            <stop offset="100%" stopColor="rgba(168, 85, 247, 0)" />
          </linearGradient>
        </defs>

        <motion.path
          fill="none"
          stroke="url(#waveCyan)"
          strokeWidth="2.2"
          animate={{
            d: active
              ? [
                  'M 0 60 Q 40 18, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 98, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 24, 80 60 T 160 60 T 240 60 T 320 60',
                ]
              : [
                  'M 0 60 Q 40 48, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 72, 80 60 T 160 60 T 240 60 T 320 60',
                  'M 0 60 Q 40 48, 80 60 T 160 60 T 240 60 T 320 60',
                ],
          }}
          transition={{
            repeat: Infinity,
            duration: isListening ? 0.75 : isSpeaking ? 0.9 : 2.8,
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
                  'M 0 60 Q 50 96, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 24, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 96, 100 60 T 200 60 T 320 60',
                ]
              : [
                  'M 0 60 Q 50 70, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 50, 100 60 T 200 60 T 320 60',
                  'M 0 60 Q 50 70, 100 60 T 200 60 T 320 60',
                ],
          }}
          transition={{
            repeat: Infinity,
            duration: isListening ? 0.95 : isSpeaking ? 1.1 : 3.2,
            ease: 'easeInOut',
          }}
        />
      </svg>
    </div>
  );
}
