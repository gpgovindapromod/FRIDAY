import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { Mic, MicOff, Send, Sparkles, User, Home, Trash2 } from 'lucide-react';
import VoiceOrb from './VoiceOrb';

export default function VoiceWorkspace({
  historyCards,
  orbState,
  transcript,
  activeResult,
  messages,
  onCommand,
  onToggleVoice,
  onGoHome,
}) {
  const [input, setInput] = useState('');
  const feedEndRef = useRef(null);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, activeResult]);

  const submitText = (e) => {
    e.preventDefault();
    if (!input.trim()) return;
    onCommand(input, 'Text Command');
    setInput('');
  };

  return (
    <motion.main
      key="dashboard"
      initial={{ opacity: 0, y: 10 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -10 }}
      transition={{ duration: 0.3 }}
      style={{
        position: 'relative',
        zIndex: 1,
        flex: 1,
        width: '100%',
        maxWidth: '1280px',
        margin: '0 auto',
        display: 'grid',
        gridTemplateColumns: 'minmax(320px, 1.05fr) minmax(360px, 1fr)',
        gap: '24px',
        alignItems: 'stretch',
        paddingBottom: '16px',
      }}
    >
      {/* Left Stage: Acoustic Voice Core + Command Bar */}
      <section
        style={{
          background: 'rgba(18, 19, 36, 0.72)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: '24px',
          padding: '28px',
          backdropFilter: 'blur(18px)',
          display: 'flex',
          flexDirection: 'column',
          alignItems: 'center',
          justifyContent: 'space-between',
          minHeight: '580px',
        }}
      >
        <div style={{ width: '100%', display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span className="mono" style={{ fontSize: '0.74rem', color: '#22d3ee', letterSpacing: '0.12em' }}>
            ACOUSTIC CORE
          </span>
          <button
            onClick={onGoHome}
            style={{
              padding: '6px 12px',
              borderRadius: '999px',
              background: 'rgba(255,255,255,0.06)',
              border: '1px solid rgba(255,255,255,0.1)',
              color: '#cbd5e1',
              fontSize: '0.78rem',
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              gap: '6px',
            }}
          >
            <Home size={13} /> Home
          </button>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '10px', margin: '12px 0' }}>
          <VoiceOrb state={orbState} onClick={onToggleVoice} />
          <div style={{ fontSize: '1.35rem', fontWeight: 500, color: '#f8fafc' }}>
            {orbState === 'listening'
              ? 'Listening...'
              : orbState === 'processing'
              ? 'Thinking...'
              : orbState === 'speaking'
              ? 'Speaking...'
              : 'Tap Orb to Speak'}
          </div>
          <p className="mono" style={{ fontSize: '0.82rem', color: '#22d3ee', textAlign: 'center', maxWidth: '380px' }}>
            {transcript}
          </p>
        </div>

        {/* Quick Command Chips */}
        <div style={{ width: '100%', display: 'flex', flexDirection: 'column', gap: '14px' }}>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '8px', justifyContent: 'center' }}>
            {historyCards.slice(0, 6).map((item) => (
              <button
                key={item.label}
                onClick={() => onCommand(item.cmd, item.label)}
                style={{
                  padding: '6px 12px',
                  borderRadius: '999px',
                  background: 'rgba(255, 255, 255, 0.05)',
                  border: '1px solid rgba(255, 255, 255, 0.1)',
                  color: '#cbd5e1',
                  fontSize: '0.76rem',
                  cursor: 'pointer',
                }}
              >
                {item.cmd}
              </button>
            ))}
          </div>

          {/* Always-accessible Voice + Text Command Bar */}
          <form
            onSubmit={submitText}
            style={{
              display: 'flex',
              alignItems: 'center',
              gap: '8px',
              background: 'rgba(10, 11, 22, 0.85)',
              border: '1px solid rgba(34, 211, 238, 0.28)',
              borderRadius: '16px',
              padding: '8px 10px 8px 14px',
            }}
          >
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask FRIDAY anything..."
              style={{
                flex: 1,
                background: 'transparent',
                border: 'none',
                outline: 'none',
                color: '#f8fafc',
                fontSize: '0.94rem',
              }}
            />
            <button
              type="button"
              onClick={onToggleVoice}
              title={orbState === 'listening' ? 'Stop listening' : 'Speak'}
              style={{
                width: '38px',
                height: '38px',
                borderRadius: '11px',
                border: '1px solid rgba(255,255,255,0.1)',
                background: orbState === 'listening' ? '#ef4444' : 'rgba(255,255,255,0.06)',
                color: '#fff',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
              }}
            >
              {orbState === 'listening' ? <MicOff size={16} /> : <Mic size={16} />}
            </button>
            <button
              type="submit"
              disabled={!input.trim()}
              style={{
                padding: '9px 15px',
                borderRadius: '11px',
                border: 'none',
                background: '#22d3ee',
                color: '#0c0d1a',
                fontWeight: 600,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                opacity: input.trim() ? 1 : 0.45,
              }}
            >
              <Send size={15} />
            </button>
          </form>
        </div>
      </section>

      {/* Right Stage: Spacious Response Stream */}
      <section
        style={{
          background: 'rgba(18, 19, 36, 0.72)',
          border: '1px solid rgba(255, 255, 255, 0.08)',
          borderRadius: '24px',
          padding: '24px',
          backdropFilter: 'blur(18px)',
          display: 'flex',
          flexDirection: 'column',
          maxHeight: '620px',
        }}
      >
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            paddingBottom: '14px',
            borderBottom: '1px solid rgba(255,255,255,0.08)',
            marginBottom: '16px',
          }}
        >
          <div>
            <span className="mono" style={{ fontSize: '0.74rem', color: '#22d3ee', letterSpacing: '0.1em' }}>
              RESPONSE STREAM
            </span>
            <div style={{ fontSize: '0.82rem', color: '#94a3b8', marginTop: '2px' }}>
              {activeResult.category}
            </div>
          </div>
          <Trash2 size={15} color="#64748b" />
        </div>

        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            display: 'flex',
            flexDirection: 'column',
            gap: '14px',
            paddingRight: '6px',
          }}
        >
          {messages.length === 0 ? (
            <div
              style={{
                padding: '18px',
                borderRadius: '16px',
                background: 'rgba(34, 211, 238, 0.06)',
                border: '1px solid rgba(34, 211, 238, 0.2)',
                color: '#cbd5e1',
                fontSize: '0.92rem',
                lineHeight: 1.6,
              }}
            >
              {activeResult.response}
            </div>
          ) : (
            <AnimatePresence initial={false}>
              {[...messages].reverse().map((m) => (
                <motion.div
                  key={m.id}
                  initial={{ opacity: 0, y: 10 }}
                  animate={{ opacity: 1, y: 0 }}
                  style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}
                >
                  <div
                    style={{
                      alignSelf: 'flex-end',
                      maxWidth: '85%',
                      padding: '10px 14px',
                      borderRadius: '14px 14px 4px 14px',
                      background: 'rgba(34, 211, 238, 0.12)',
                      border: '1px solid rgba(34, 211, 238, 0.28)',
                      fontSize: '0.88rem',
                      color: '#f8fafc',
                    }}
                  >
                    <div className="mono" style={{ fontSize: '0.68rem', color: '#22d3ee', marginBottom: '4px', display: 'flex', gap: '6px', alignItems: 'center' }}>
                      <User size={11} /> YOU · {m.time}
                    </div>
                    {m.cmd}
                  </div>

                  <div
                    style={{
                      alignSelf: 'flex-start',
                      maxWidth: '92%',
                      padding: '12px 16px',
                      borderRadius: '14px 14px 14px 4px',
                      background: 'rgba(31, 32, 56, 0.85)',
                      border: '1px solid rgba(255, 255, 255, 0.08)',
                      fontSize: '0.9rem',
                      lineHeight: 1.6,
                      color: '#e2e8f0',
                      whiteSpace: 'pre-wrap',
                    }}
                  >
                    <div className="mono" style={{ fontSize: '0.68rem', color: '#a855f7', marginBottom: '5px', display: 'flex', gap: '6px', alignItems: 'center' }}>
                      <Sparkles size={11} /> FRIDAY
                    </div>
                    {m.reply}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
          )}
          <div ref={feedEndRef} />
        </div>
      </section>
    </motion.main>
  );
}
