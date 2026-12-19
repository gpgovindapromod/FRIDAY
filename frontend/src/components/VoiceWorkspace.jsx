import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Mic,
  MicOff,
  Send,
  Sparkles,
  User,
  Trash2,
  ImagePlus,
  X,
  Zap,
  Brain,
  WifiOff,
  Activity,
  Radio,
  PhoneOff,
  Square,
  MessageSquareText,
} from 'lucide-react';
import VoiceOrb from './VoiceOrb';
import MarkdownMessage from './MarkdownMessage';

const MODE_OPTIONS = [
  { id: 'auto', label: 'Auto', icon: Zap },
  { id: 'reasoning', label: 'Deep Think', icon: Brain },
  { id: 'offline', label: 'Offline', icon: WifiOff },
];

export default function VoiceWorkspace({
  historyCards,
  orbState,
  audioLevel,
  audioLevelRef,
  transcript,
  activeTool,
  messages,
  preferences,
  selectedModel,
  duplexEnabled,
  duplexConnected,
  duplexMuted,
  onSelectModel,
  onCommand,
  onRunBriefing,
  onClearMessages,
  onToggleVoice,
  onToggleDuplex,
  onToggleMute,
  onInterrupt,
}) {
  const [input, setInput] = useState('');
  const [attachedImage, setAttachedImage] = useState(null);
  const [showLiveTranscript, setShowLiveTranscript] = useState(false);
  const feedEndRef = useRef(null);
  const fileInputRef = useRef(null);

  useEffect(() => {
    feedEndRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, activeTool, showLiveTranscript]);

  const handleImagePick = (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    const reader = new FileReader();
    reader.onload = () => {
      const result = String(reader.result || '');
      const commaIdx = result.indexOf(',');
      if (commaIdx > -1) {
        setAttachedImage({
          mime_type: file.type || 'image/jpeg',
          data_base64: result.slice(commaIdx + 1),
          preview: result,
        });
      }
    };
    reader.readAsDataURL(file);
    e.target.value = '';
  };

  const submitText = (e) => {
    e.preventDefault();
    if (!input.trim() && !attachedImage) return;
    const images = attachedImage
      ? [{ mime_type: attachedImage.mime_type, data_base64: attachedImage.data_base64 }]
      : [];
    onCommand(input || 'Analyze this image', attachedImage ? 'Vision Query' : 'Text Command', images);
    setInput('');
    setAttachedImage(null);
  };

  const latestTurn = messages[0] || null;
  const canInterrupt = orbState === 'speaking' || orbState === 'processing' || orbState === 'transcribing';

  const statusHeadline = duplexMuted
    ? 'Microphone Muted'
    : orbState === 'listening'
    ? 'Listening — speak anytime'
    : orbState === 'transcribing'
    ? 'Processing speech...'
    : orbState === 'processing'
    ? activeTool
      ? `Running ${activeTool}...`
      : 'Thinking...'
    : orbState === 'speaking'
    ? duplexEnabled
      ? 'Speaking — just talk to interrupt'
      : 'Speaking — tap orb to interrupt'
    : 'Tap Orb to Speak';

  const modePill = (
    <div
      style={{
        display: 'inline-flex',
        padding: '3px',
        borderRadius: '10px',
        background: 'rgba(7, 8, 13, 0.7)',
        border: '1px solid rgba(255,255,255,0.1)',
        gap: '2px',
      }}
    >
      {MODE_OPTIONS.map((opt) => {
        const Icon = opt.icon;
        const active = selectedModel === opt.id;
        return (
          <button
            key={opt.id}
            type="button"
            onClick={() => onSelectModel(opt.id)}
            style={{
              display: 'inline-flex',
              alignItems: 'center',
              gap: '5px',
              padding: '5px 10px',
              borderRadius: '8px',
              border: 'none',
              background: active ? 'rgba(34, 211, 238, 0.16)' : 'transparent',
              color: active ? 'var(--cyan)' : '#94a3b8',
              fontSize: '0.75rem',
              fontWeight: active ? 600 : 500,
              cursor: 'pointer',
            }}
          >
            <Icon size={12} />
            <span>{opt.label}</span>
          </button>
        );
      })}
    </div>
  );

  // Dedicated distraction-free Full-Duplex Live Voice Stage
  if (duplexEnabled) {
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

  return (
    <motion.main
      key="dashboard"
      className="cockpit-shell"
      initial={{ opacity: 0, y: 8 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -8 }}
      transition={{ duration: 0.25 }}
      style={{ position: 'relative', zIndex: 1 }}
    >
      {/* Left Rail: Acoustic Orb + Live Duplex Launcher */}
      <aside className="cockpit-rail">
        <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
          <span className="mono" style={{ fontSize: '0.72rem', color: 'var(--cyan)', letterSpacing: '0.12em' }}>
            ACOUSTIC CORE
          </span>
          <span
            className="mono"
            style={{
              fontSize: '0.68rem',
              padding: '3px 8px',
              borderRadius: '999px',
              background: orbState === 'idle' ? 'rgba(148,163,184,0.12)' : 'rgba(34,211,238,0.16)',
              color: orbState === 'idle' ? '#94a3b8' : 'var(--cyan)',
              textTransform: 'uppercase',
            }}
          >
            {orbState}
          </span>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', alignItems: 'center', gap: '10px', margin: '10px 0' }}>
          <div style={{ transform: 'scale(0.88)', transformOrigin: 'center' }}>
            <VoiceOrb state={orbState} audioLevel={audioLevel} levelRef={audioLevelRef} onClick={onToggleVoice} />
          </div>
          <div style={{ fontSize: '1.04rem', fontWeight: 500, color: '#f8fafc', textAlign: 'center' }}>
            {statusHeadline}
          </div>
          <button
            type="button"
            onClick={onToggleDuplex}
            style={{
              width: '100%',
              padding: '10px 14px',
              borderRadius: '12px',
              background: 'linear-gradient(135deg, rgba(34, 211, 238, 0.2), rgba(168, 85, 247, 0.18))',
              border: '1px solid rgba(34, 211, 238, 0.5)',
              color: '#f8fafc',
              fontSize: '0.82rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'inline-flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '8px',
            }}
          >
            <Radio size={15} color="var(--cyan)" />
            <span>Start Live Full Duplex</span>
          </button>
          <p className="mono" style={{ fontSize: '0.75rem', color: '#94a3b8', textAlign: 'center', lineHeight: 1.4 }}>
            {transcript}
          </p>
        </div>

        <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
          <button
            type="button"
            onClick={onRunBriefing}
            style={{
              padding: '9px 12px',
              borderRadius: '11px',
              background: 'rgba(34, 211, 238, 0.12)',
              border: '1px solid rgba(34, 211, 238, 0.35)',
              color: 'var(--cyan)',
              fontSize: '0.78rem',
              fontWeight: 600,
              cursor: 'pointer',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              gap: '7px',
              marginBottom: '4px',
            }}
          >
            <Activity size={14} /> Run Status Briefing
          </button>
          <span className="mono" style={{ fontSize: '0.68rem', color: '#64748b', letterSpacing: '0.1em' }}>
            QUICK PROMPTS
          </span>
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: '6px' }}>
            {historyCards.slice(0, 6).map((item) => (
              <button
                key={item.label}
                onClick={() => onCommand(item.cmd, item.label)}
                style={{
                  padding: '6px 10px',
                  borderRadius: '10px',
                  background: 'rgba(255, 255, 255, 0.04)',
                  border: '1px solid rgba(255, 255, 255, 0.08)',
                  color: '#cbd5e1',
                  fontSize: '0.74rem',
                  cursor: 'pointer',
                  textAlign: 'left',
                }}
              >
                {item.cmd}
              </button>
            ))}
          </div>
        </div>
      </aside>

      {/* Main Stage */}
      <section className="cockpit-stage">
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
            <span className="mono" style={{ fontSize: '0.74rem', color: 'var(--cyan)', letterSpacing: '0.1em' }}>
              WORKSPACE
            </span>
            <span style={{ color: '#475569' }}>·</span>
            <span style={{ fontSize: '0.82rem', color: '#94a3b8' }}>
              {activeTool
                ? `Executing ${activeTool}...`
                : `${(preferences?.persona_mode || 'friday_classic').replace('_', ' ')} · ${preferences?.address_as || 'Sir'}`}
            </span>
          </div>

          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            {modePill}
            <button
              onClick={onClearMessages}
              title="Clear conversation"
              style={{
                padding: '6px 9px',
                borderRadius: '8px',
                background: 'rgba(255,255,255,0.04)',
                border: '1px solid rgba(255,255,255,0.08)',
                color: '#94a3b8',
                cursor: 'pointer',
                display: 'inline-flex',
                alignItems: 'center',
                gap: '5px',
                fontSize: '0.75rem',
              }}
            >
              <Trash2 size={13} /> Clear
            </button>
          </div>
        </div>

        {/* Scrollable Message Canvas */}
        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            padding: '22px 26px',
            display: 'flex',
            flexDirection: 'column',
            gap: '18px',
          }}
        >
          {messages.length === 0 ? (
            <div
              style={{
                margin: 'auto',
                maxWidth: '560px',
                textAlign: 'center',
                padding: '28px',
                borderRadius: '20px',
                background: 'rgba(34, 211, 238, 0.04)',
                border: '1px solid rgba(34, 211, 238, 0.16)',
              }}
            >
              <Sparkles size={24} color="var(--cyan)" style={{ marginBottom: '10px' }} />
              <h2 style={{ fontSize: '1.25rem', fontWeight: 600, color: '#f8fafc', marginBottom: '8px' }}>
                At your service, {preferences?.address_as || 'Sir'}.
              </h2>
              <p style={{ color: '#94a3b8', fontSize: '0.92rem', lineHeight: 1.6, marginBottom: '16px' }}>
                Switch into hands-free Full Duplex mode anytime to speak naturally and interrupt mid-sentence, or type below.
              </p>
              <button
                type="button"
                onClick={onToggleDuplex}
                style={{
                  padding: '10px 20px',
                  borderRadius: '999px',
                  background: 'var(--cyan)',
                  border: 'none',
                  color: '#07080d',
                  fontSize: '0.84rem',
                  fontWeight: 700,
                  cursor: 'pointer',
                  display: 'inline-flex',
                  alignItems: 'center',
                  gap: '8px',
                }}
              >
                <Radio size={15} />
                <span>Enter Live Full Duplex</span>
              </button>
            </div>
          ) : (
            <AnimatePresence initial={false}>
              {[...messages].reverse().map((m) => (
                <motion.div
                  key={m.id}
                  initial={{ opacity: 0, y: 8 }}
                  animate={{ opacity: 1, y: 0 }}
                  style={{ display: 'flex', flexDirection: 'column', gap: '10px', maxWidth: '920px', width: '100%', margin: '0 auto' }}
                >
                  <div
                    style={{
                      alignSelf: 'flex-end',
                      maxWidth: '78%',
                      padding: '10px 15px',
                      borderRadius: '16px 16px 4px 16px',
                      background: 'rgba(34, 211, 238, 0.13)',
                      border: '1px solid rgba(34, 211, 238, 0.3)',
                      fontSize: '0.92rem',
                      color: '#f8fafc',
                    }}
                  >
                    <div className="mono" style={{ fontSize: '0.67rem', color: 'var(--cyan)', marginBottom: '4px', display: 'flex', gap: '6px', alignItems: 'center' }}>
                      <User size={11} /> YOU · {m.time}
                    </div>
                    {m.cmd}
                  </div>

                  <div
                    style={{
                      alignSelf: 'flex-start',
                      width: '100%',
                      padding: '16px 20px',
                      borderRadius: '16px 16px 16px 4px',
                      background: 'rgba(24, 27, 48, 0.85)',
                      border: '1px solid rgba(255, 255, 255, 0.08)',
                    }}
                  >
                    <div className="mono" style={{ fontSize: '0.68rem', color: '#a855f7', marginBottom: '8px', display: 'flex', gap: '6px', alignItems: 'center' }}>
                      <Sparkles size={11} /> FRIDAY {m.model ? `· ${m.model}` : ''}
                    </div>
                    {m.reply ? <MarkdownMessage content={m.reply} /> : <span style={{ color: '#94a3b8' }}>Thinking...</span>}
                    {m.generatedImage && (
                      <img
                        src={m.generatedImage}
                        alt="FRIDAY generated visual"
                        style={{
                          marginTop: '12px',
                          width: '100%',
                          maxWidth: '420px',
                          borderRadius: '14px',
                          display: 'block',
                          border: '1px solid rgba(255,255,255,0.1)',
                        }}
                      />
                    )}
                  </div>
                </motion.div>
              ))}
            </AnimatePresence>
          )}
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

        {/* Docked Composer Bar */}
        <div
          style={{
            padding: '14px 22px 18px',
            borderTop: '1px solid rgba(255,255,255,0.07)',
            background: 'rgba(10, 12, 24, 0.6)',
          }}
        >
          {attachedImage && (
            <div style={{ maxWidth: '920px', margin: '0 auto 10px', display: 'flex', alignItems: 'center', gap: '10px', padding: '6px 12px', borderRadius: '12px', background: 'rgba(34,211,238,0.08)', border: '1px solid rgba(34,211,238,0.25)' }}>
              <img src={attachedImage.preview} alt="Attachment" style={{ width: '36px', height: '36px', objectFit: 'cover', borderRadius: '6px' }} />
              <span style={{ fontSize: '0.8rem', color: '#cbd5e1', flex: 1 }}>Image ready for vision analysis</span>
              <button type="button" onClick={() => setAttachedImage(null)} style={{ background: 'none', border: 'none', color: '#94a3b8', cursor: 'pointer' }}>
                <X size={15} />
              </button>
            </div>
          )}

          <form
            onSubmit={submitText}
            style={{
              maxWidth: '920px',
              margin: '0 auto',
              display: 'flex',
              alignItems: 'center',
              gap: '10px',
              background: 'rgba(18, 21, 38, 0.92)',
              border: '1px solid rgba(255, 255, 255, 0.1)',
              borderRadius: '16px',
              padding: '8px 12px',
            }}
          >
            <input ref={fileInputRef} type="file" accept="image/*" style={{ display: 'none' }} onChange={handleImagePick} />
            <button
              type="button"
              onClick={() => fileInputRef.current?.click()}
              title="Attach image for vision analysis"
              style={{
                background: 'none',
                border: 'none',
                color: '#94a3b8',
                cursor: 'pointer',
                display: 'flex',
                padding: '6px',
              }}
            >
              <ImagePlus size={18} />
            </button>
            <input
              type="text"
              value={input}
              onChange={(e) => setInput(e.target.value)}
              placeholder="Ask FRIDAY anything — search, stocks, code, images, tasks..."
              style={{
                flex: 1,
                background: 'transparent',
                border: 'none',
                outline: 'none',
                color: '#f8fafc',
                fontSize: '0.95rem',
              }}
            />
            <button
              type="button"
              onClick={onToggleVoice}
              title={orbState === 'listening' ? 'Stop listening (Ctrl+Space)' : 'Speak (Ctrl+Space)'}
              style={{
                width: '40px',
                height: '40px',
                borderRadius: '12px',
                border: '1px solid rgba(255,255,255,0.1)',
                background: orbState === 'listening' ? '#ef4444' : 'rgba(255,255,255,0.06)',
                color: '#fff',
                display: 'flex',
                alignItems: 'center',
                justifyContent: 'center',
                cursor: 'pointer',
              }}
            >
              {orbState === 'listening' ? <MicOff size={17} /> : <Mic size={17} />}
            </button>
            <button
              type="submit"
              disabled={!input.trim() && !attachedImage}
              style={{
                padding: '10px 16px',
                borderRadius: '12px',
                border: 'none',
                background: 'var(--cyan)',
                color: '#0c0d1a',
                fontWeight: 600,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                opacity: input.trim() || attachedImage ? 1 : 0.45,
              }}
            >
              <Send size={15} />
            </button>
          </form>
        </div>
      </section>
    </motion.main>
  );
}
