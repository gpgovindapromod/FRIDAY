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

import DuplexCallView from './workspace/DuplexCallView';
import WorkspaceSidebar from './workspace/WorkspaceSidebar';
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
      <DuplexCallView
        orbState={orbState}
        audioLevel={audioLevel}
        audioLevelRef={audioLevelRef}
        onToggleVoice={onToggleVoice}
        onToggleDuplex={onToggleDuplex}
        onInterrupt={onInterrupt}
        onToggleMute={onToggleMute}
        onClearMessages={onClearMessages}
        canInterrupt={canInterrupt}
        feedEndRef={feedEndRef}
        duplexConnected={duplexConnected}
        duplexMuted={duplexMuted}
        showLiveTranscript={showLiveTranscript}
        setShowLiveTranscript={setShowLiveTranscript}
        activeTool={activeTool}
        preferences={preferences}
        statusHeadline={statusHeadline}
        transcript={transcript}
        messages={messages}
        latestTurn={latestTurn}
        modePill={modePill}
        input={input}
        setInput={setInput}
        submitText={submitText}
        attachedImage={attachedImage}
      />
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
      <WorkspaceSidebar
        orbState={orbState}
        audioLevel={audioLevel}
        audioLevelRef={audioLevelRef}
        onToggleVoice={onToggleVoice}
        onToggleDuplex={onToggleDuplex}
        onRunBriefing={onRunBriefing}
        onCommand={onCommand}
        historyCards={historyCards}
        statusHeadline={statusHeadline}
        transcript={transcript}
      />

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
