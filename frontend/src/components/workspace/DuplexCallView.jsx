import { motion } from 'framer-motion';
import {
  MessageSquareText,
  Mic,
  MicOff,
  PhoneOff,
  Send,
  Square,
  Trash2,
} from 'lucide-react';
import VoiceOrb from '../VoiceOrb';
import MarkdownMessage from '../MarkdownMessage';

export default function DuplexCallView({
  orbState,
  audioLevel,
  audioLevelRef,
  onToggleVoice,
  onToggleDuplex,
  onInterrupt,
  onToggleMute,
  onClearMessages,
  canInterrupt,
  feedEndRef,
  duplexConnected,
  duplexMuted,
  showLiveTranscript,
  setShowLiveTranscript,
  activeTool,
  preferences,
  statusHeadline,
  transcript,
  messages,
  latestTurn,
  modePill,
  input,
  setInput,
  submitText,
  attachedImage,
}) {
    return (
      <motion.main
        key="duplex-stage"
        initial={{ opacity: 0, scale: 0.99 }}
        animate={{ opacity: 1, scale: 1 }}
        exit={{ opacity: 0 }}
        transition={{ duration: 0.2 }}
        style={{
          position: 'relative',
          zIndex: 1,
          display: 'grid',
          gridTemplateColumns: showLiveTranscript ? 'minmax(0, 1fr) 420px' : 'minmax(0, 1fr)',
          gap: '18px',
          height: 'calc(100dvh - 88px)',
          minHeight: '540px',
          width: '100%',
          maxWidth: '1520px',
          margin: '0 auto',
        }}
      >
        <section
          className="cockpit-stage"
          style={{
            background:
              'radial-gradient(circle at 50% 35%, rgba(34, 211, 238, 0.08), rgba(11, 13, 24, 0.9) 65%)',
          }}
        >
          {/* Live Call HUD Bar */}
          <div
            style={{
              padding: '14px 22px',
              borderBottom: '1px solid rgba(255,255,255,0.08)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'space-between',
              gap: '12px',
              flexWrap: 'wrap',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
              <span
                style={{
                  width: '9px',
                  height: '9px',
                  borderRadius: '50%',
                  background: duplexConnected ? 'var(--cyan)' : '#f59e0b',
                  boxShadow: duplexConnected ? '0 0 12px var(--cyan)' : 'none',
                }}
              />
              <span className="mono" style={{ fontSize: '0.76rem', color: 'var(--cyan)', letterSpacing: '0.1em' }}>
                {duplexConnected ? 'LIVE FULL DUPLEX' : 'RECONNECTING LINK...'}
              </span>
              <span style={{ color: '#475569' }}>·</span>
              <span style={{ fontSize: '0.82rem', color: '#94a3b8' }}>
                {preferences?.address_as || 'Sir'}
              </span>
            </div>

            <div style={{ display: 'flex', alignItems: 'center', gap: '10px', flexWrap: 'wrap' }}>
              {modePill}
              <button
                type="button"
                onClick={() => setShowLiveTranscript((v) => !v)}
                style={{
                  padding: '6px 11px',
                  borderRadius: '9px',
                  background: showLiveTranscript ? 'rgba(34,211,238,0.16)' : 'rgba(255,255,255,0.05)',
                  border: showLiveTranscript
                    ? '1px solid rgba(34,211,238,0.45)'
                    : '1px solid rgba(255,255,255,0.1)',
                  color: showLiveTranscript ? 'var(--cyan)' : '#cbd5e1',
                  fontSize: '0.76rem',
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '6px',
                }}
              >
                <MessageSquareText size={13} />
                <span>Transcript ({messages.length})</span>
              </button>
              <button
                type="button"
                onClick={onToggleDuplex}
                style={{
                  padding: '6px 12px',
                  borderRadius: '9px',
                  background: 'rgba(239, 68, 68, 0.16)',
                  border: '1px solid rgba(239, 68, 68, 0.45)',
                  color: '#fca5a5',
                  fontSize: '0.76rem',
                  fontWeight: 600,
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '6px',
                }}
              >
                <PhoneOff size={13} />
                <span>End Live</span>
              </button>
            </div>
          </div>

          {/* Centered Interactive Voice Stage */}
          <div
            style={{
              flex: 1,
              display: 'flex',
              flexDirection: 'column',
              alignItems: 'center',
              justifyContent: 'center',
              padding: '20px 26px',
              gap: '18px',
              overflowY: 'auto',
            }}
          >
            <VoiceOrb
              size="lg"
              state={duplexMuted ? 'idle' : orbState}
              audioLevel={audioLevel}
              levelRef={audioLevelRef}
              onClick={canInterrupt ? onInterrupt : onToggleMute}
            />

            <div style={{ textAlign: 'center', maxWidth: '680px', width: '100%' }}>
              <div
                className="mono"
                style={{
                  display: 'inline-block',
                  padding: '5px 14px',
                  borderRadius: '999px',
                  fontSize: '0.75rem',
                  letterSpacing: '0.08em',
                  marginBottom: '14px',
                  background: duplexMuted
                    ? 'rgba(239, 68, 68, 0.15)'
                    : orbState === 'speaking'
                      ? 'rgba(56, 189, 248, 0.18)'
                      : 'rgba(34, 211, 238, 0.14)',
                  border: duplexMuted
                    ? '1px solid rgba(239, 68, 68, 0.4)'
                    : '1px solid rgba(34, 211, 238, 0.35)',
                  color: duplexMuted ? '#fca5a5' : 'var(--cyan)',
                  textTransform: 'uppercase',
                }}
              >
                {statusHeadline}
              </div>

              {/* Real-time Dual Captions */}
              <div
                style={{
                  padding: '18px 22px',
                  borderRadius: '18px',
                  background: 'rgba(13, 16, 30, 0.72)',
                  border: '1px solid rgba(255,255,255,0.08)',
                  textAlign: 'left',
                  display: 'flex',
                  flexDirection: 'column',
                  gap: '10px',
                }}
              >
                <div style={{ fontSize: '0.84rem', color: '#94a3b8' }}>
                  <span className="mono" style={{ color: 'var(--cyan)', marginRight: '8px', fontSize: '0.72rem' }}>
                    YOU
                  </span>
                  {latestTurn?.cmd || transcript}
                </div>
                {latestTurn && (
                  <div style={{ fontSize: '1.02rem', lineHeight: 1.55, color: '#f8fafc' }}>
                    <span className="mono" style={{ color: '#a855f7', marginRight: '8px', fontSize: '0.72rem' }}>
                      FRIDAY
                    </span>
                    {latestTurn.reply ? (
                      <span>{latestTurn.reply}</span>
                    ) : (
                      <span style={{ color: '#94a3b8' }}>Thinking...</span>
                    )}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Ergonomic Call Control Bar + Optional Quick Input */}
          <div
            style={{
              padding: '14px 22px 18px',
              borderTop: '1px solid rgba(255,255,255,0.08)',
              background: 'rgba(10, 12, 24, 0.7)',
              display: 'flex',
              flexDirection: 'column',
              gap: '12px',
            }}
          >
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'center', gap: '10px', flexWrap: 'wrap' }}>
              <button
                type="button"
                onClick={onToggleMute}
                style={{
                  padding: '10px 18px',
                  borderRadius: '999px',
                  background: duplexMuted ? 'rgba(239, 68, 68, 0.2)' : 'rgba(255,255,255,0.07)',
                  border: duplexMuted ? '1px solid rgba(239, 68, 68, 0.55)' : '1px solid rgba(255,255,255,0.12)',
                  color: duplexMuted ? '#fca5a5' : '#f8fafc',
                  fontWeight: 600,
                  fontSize: '0.84rem',
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '8px',
                }}
              >
                {duplexMuted ? <MicOff size={16} /> : <Mic size={16} />}
                <span>{duplexMuted ? 'Unmute Mic' : 'Mute Mic'}</span>
              </button>

              {canInterrupt && (
                <button
                  type="button"
                  onClick={onInterrupt}
                  style={{
                    padding: '10px 18px',
                    borderRadius: '999px',
                    background: 'rgba(245, 158, 11, 0.18)',
                    border: '1px solid rgba(245, 158, 11, 0.5)',
                    color: '#fcd34d',
                    fontWeight: 600,
                    fontSize: '0.84rem',
                    cursor: 'pointer',
                    display: 'inline-flex',
                    alignItems: 'center',
                    gap: '8px',
                  }}
                >
                  <Square size={14} />
                  <span>Interrupt</span>
                </button>
              )}

              <button
                type="button"
                onClick={onToggleDuplex}
                style={{
                  padding: '10px 18px',
                  borderRadius: '999px',
                  background: 'rgba(239, 68, 68, 0.16)',
                  border: '1px solid rgba(239, 68, 68, 0.45)',
                  color: '#fca5a5',
                  fontWeight: 600,
                  fontSize: '0.84rem',
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '8px',
                }}
              >
                <PhoneOff size={15} />
                <span>End Call</span>
              </button>
            </div>

            <form
              onSubmit={submitText}
              style={{
                maxWidth: '720px',
                width: '100%',
                margin: '0 auto',
                display: 'flex',
                alignItems: 'center',
                gap: '8px',
                background: 'rgba(18, 21, 38, 0.9)',
                border: '1px solid rgba(255,255,255,0.1)',
                borderRadius: '14px',
                padding: '6px 10px',
              }}
            >
              <input
                type="text"
                value={input}
                onChange={(e) => setInput(e.target.value)}
                placeholder="Or type a message / paste a link mid-call..."
                style={{
                  flex: 1,
                  background: 'transparent',
                  border: 'none',
                  outline: 'none',
                  color: '#f8fafc',
                  fontSize: '0.9rem',
                  padding: '4px 6px',
                }}
              />
              <button
                type="submit"
                disabled={!input.trim()}
                style={{
                  padding: '7px 14px',
                  borderRadius: '10px',
                  border: 'none',
                  background: 'var(--cyan)',
                  color: '#0c0d1a',
                  fontWeight: 600,
                  cursor: 'pointer',
                  opacity: input.trim() ? 1 : 0.4,
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '5px',
                }}
              >
                <Send size={14} />
              </button>
            </form>
          </div>
        </section>

        {/* Collapsible Live Transcript Drawer */}
        {showLiveTranscript && (
          <aside className="cockpit-stage" style={{ padding: '14px 16px' }}>
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '12px' }}>
              <span className="mono" style={{ fontSize: '0.72rem', color: 'var(--cyan)' }}>
                CONVERSATION LOG
              </span>
              <button
                type="button"
                onClick={onClearMessages}
                style={{
                  background: 'none',
                  border: 'none',
                  color: '#94a3b8',
                  cursor: 'pointer',
                  fontSize: '0.74rem',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '4px',
                }}
              >
                <Trash2 size={12} /> Clear
              </button>
            </div>
            <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '12px' }}>
              {[...messages].reverse().map((m) => (
                <div
                  key={m.id}
                  style={{
                    padding: '12px',
                    borderRadius: '12px',
                    background: 'rgba(24, 27, 48, 0.85)',
                    border: '1px solid rgba(255,255,255,0.08)',
                    display: 'flex',
                    flexDirection: 'column',
                    gap: '8px',
                  }}
                >
                  <div style={{ fontSize: '0.82rem', color: 'var(--cyan)' }}>You: {m.cmd}</div>
                  <div style={{ fontSize: '0.86rem' }}>
                    {m.reply ? <MarkdownMessage content={m.reply} /> : <span style={{ color: '#94a3b8' }}>Thinking...</span>}
                  </div>
                </div>
              ))}
              {orbState === 'processing' && (
                <div
                  style={{
                    alignSelf: 'flex-start',
                    padding: '10px 14px',
                    borderRadius: '14px',
                    background: 'rgba(10, 15, 26, 0.78)',
                    border: '1px solid var(--border-active)',
                    color: 'var(--cyan)',
                    fontSize: '0.82rem',
                  }}
                  className="mono"
                >
                  FRIDAY is thinking...
                </div>
              )}
              <div ref={feedEndRef} />
            </div>
          </aside>
        )}
      </motion.main>
    );
}
