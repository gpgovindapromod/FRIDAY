import { useState, useRef, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import {
  Send,
  Mic,
  MicOff,
  Volume2,
  VolumeX,
  Sparkles,
  Trash2,
  Terminal,
  ArrowLeft,
} from 'lucide-react';

const QUICK_PROMPTS = [
  'What can you do?',
  'Tell me a joke',
  'What time is it?',
  'System information',
  'Stock price of AAPL',
  'Calculate 42 * 18',
];

export default function AssistantWorkspace({ initialPrompt = '', onBack, backendOnline }) {
  const [messages, setMessages] = useState([
    {
      id: 'welcome',
      role: 'assistant',
      text: "Hello! I'm FRIDAY. Ask me anything—check weather, stocks, system stats, run calculations, or manage your notes and tasks.",
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    },
  ]);
  const [input, setInput] = useState('');
  const [loading, setLoading] = useState(false);
  const [listening, setListening] = useState(false);
  const [voiceEnabled, setVoiceEnabled] = useState(false);
  const bottomRef = useRef(null);
  const recognitionRef = useRef(null);
  const hasSentInitial = useRef(false);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' });
  }, [messages, loading]);

  useEffect(() => {
    if (initialPrompt && !hasSentInitial.current) {
      hasSentInitial.current = true;
      sendCommand(initialPrompt);
    }
  }, [initialPrompt]);

  const speakText = (text) => {
    if (!voiceEnabled || !('speechSynthesis' in window)) return;
    window.speechSynthesis.cancel();
    const utterance = new SpeechSynthesisUtterance(text.replace(/[^\w\s.,!?'"-]/g, ''));
    utterance.rate = 1.05;
    window.speechSynthesis.speak(utterance);
  };

  const sendCommand = async (rawText) => {
    const command = (rawText ?? input).trim();
    if (!command || loading) return;

    const userMsg = {
      id: Date.now() + '-u',
      role: 'user',
      text: command,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    setMessages((prev) => [...prev, userMsg]);
    setInput('');
    setLoading(true);

    try {
      const res = await fetch('/api/process_command', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ command }),
      });
      const data = await res.json();
      const replyText = data.success
        ? data.response
        : data.error || 'Sorry, something went wrong.';

      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + '-a',
          role: 'assistant',
          text: replyText,
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
      speakText(replyText);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: Date.now() + '-e',
          role: 'assistant',
          text: 'Unable to reach the FRIDAY backend. Make sure `python app.py` is running on port 5000.',
          timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
      ]);
    } finally {
      setLoading(false);
    }
  };

  const toggleMic = () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert('Speech recognition is not supported in this browser. Try Chrome or Edge.');
      return;
    }

    if (listening && recognitionRef.current) {
      recognitionRef.current.stop();
      setListening(false);
      return;
    }

    const recognition = new SpeechRecognition();
    recognition.lang = 'en-US';
    recognition.interimResults = false;
    recognition.onstart = () => setListening(true);
    recognition.onend = () => setListening(false);
    recognition.onerror = () => setListening(false);
    recognition.onresult = (event) => {
      const transcript = event.results[0][0].transcript;
      sendCommand(transcript);
    };
    recognitionRef.current = recognition;
    recognition.start();
  };

  return (
    <motion.div
      initial={{ opacity: 0, y: 16 }}
      animate={{ opacity: 1, y: 0 }}
      exit={{ opacity: 0, y: -12 }}
      transition={{ duration: 0.35, ease: [0.22, 1, 0.36, 1] }}
      style={{
        minHeight: '100vh',
        paddingTop: '84px',
        paddingBottom: '24px',
        display: 'flex',
        flexDirection: 'column',
      }}
    >
      <div
        className="container"
        style={{
          flex: 1,
          display: 'flex',
          flexDirection: 'column',
          maxWidth: '860px',
          width: '100%',
        }}
      >
        {/* Top bar */}
        <div
          style={{
            display: 'flex',
            alignItems: 'center',
            justifyContent: 'space-between',
            marginBottom: '16px',
            paddingBottom: '14px',
            borderBottom: '1px solid var(--border)',
          }}
        >
          <button className="btn-secondary" onClick={onBack} style={{ padding: '7px 14px' }}>
            <ArrowLeft size={15} /> Back
          </button>

          <div style={{ display: 'flex', alignItems: 'center', gap: '10px' }}>
            <div className="status-pill">
              <span className={`status-dot ${backendOnline ? '' : 'offline'}`} />
              <span>{backendOnline ? 'FRIDAY Online' : 'Backend Offline'}</span>
            </div>

            <button
              className="btn-secondary"
              onClick={() => setVoiceEnabled((v) => !v)}
              title={voiceEnabled ? 'Mute voice output' : 'Enable voice output'}
              style={{ padding: '7px 11px' }}
            >
              {voiceEnabled ? <Volume2 size={15} /> : <VolumeX size={15} />}
            </button>

            <button
              className="btn-secondary"
              onClick={() =>
                setMessages([
                  {
                    id: 'cleared',
                    role: 'assistant',
                    text: 'Conversation cleared. How can I help you next?',
                    timestamp: new Date().toLocaleTimeString([], {
                      hour: '2-digit',
                      minute: '2-digit',
                    }),
                  },
                ])
              }
              title="Clear chat"
              style={{ padding: '7px 11px' }}
            >
              <Trash2 size={15} />
            </button>
          </div>
        </div>

        {/* Messages */}
        <div
          style={{
            flex: 1,
            overflowY: 'auto',
            display: 'flex',
            flexDirection: 'column',
            gap: '16px',
            padding: '8px 4px 20px',
          }}
        >
          <AnimatePresence initial={false}>
            {messages.map((msg) => (
              <motion.div
                key={msg.id}
                initial={{ opacity: 0, y: 12, scale: 0.98 }}
                animate={{ opacity: 1, y: 0, scale: 1 }}
                transition={{ duration: 0.25 }}
                style={{
                  alignSelf: msg.role === 'user' ? 'flex-end' : 'flex-start',
                  maxWidth: '82%',
                  background:
                    msg.role === 'user' ? 'var(--bg-card)' : 'rgba(217, 119, 87, 0.06)',
                  border: `1px solid ${
                    msg.role === 'user' ? 'var(--border-hover)' : 'rgba(217, 119, 87, 0.2)'
                  }`,
                  borderRadius:
                    msg.role === 'user' ? '18px 18px 4px 18px' : '18px 18px 18px 4px',
                  padding: '14px 18px',
                }}
              >
                <div
                  style={{
                    display: 'flex',
                    alignItems: 'center',
                    gap: '6px',
                    marginBottom: '6px',
                    fontSize: '0.74rem',
                    color: msg.role === 'user' ? 'var(--text-muted)' : 'var(--accent)',
                    fontWeight: 500,
                  }}
                >
                  {msg.role === 'assistant' ? <Sparkles size={12} /> : <Terminal size={12} />}
                  <span>{msg.role === 'assistant' ? 'FRIDAY' : 'You'}</span>
                  <span style={{ color: 'var(--text-muted)', marginLeft: 'auto' }}>
                    {msg.timestamp}
                  </span>
                </div>
                <div
                  style={{
                    whiteSpace: 'pre-wrap',
                    lineHeight: 1.6,
                    fontSize: '0.94rem',
                    color: 'var(--text-primary)',
                  }}
                >
                  {msg.text}
                </div>
              </motion.div>
            ))}
          </AnimatePresence>

          {loading && (
            <motion.div
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              style={{
                alignSelf: 'flex-start',
                padding: '12px 18px',
                borderRadius: '18px 18px 18px 4px',
                background: 'rgba(217, 119, 87, 0.06)',
                border: '1px solid rgba(217, 119, 87, 0.2)',
                display: 'flex',
                gap: '6px',
                alignItems: 'center',
              }}
            >
              {[0, 1, 2].map((i) => (
                <motion.span
                  key={i}
                  animate={{ opacity: [0.3, 1, 0.3], y: [0, -3, 0] }}
                  transition={{ repeat: Infinity, duration: 0.9, delay: i * 0.15 }}
                  style={{
                    width: '6px',
                    height: '6px',
                    borderRadius: '50%',
                    background: 'var(--accent)',
                    display: 'inline-block',
                  }}
                />
              ))}
            </motion.div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Quick prompts */}
        <div
          style={{
            display: 'flex',
            gap: '8px',
            flexWrap: 'wrap',
            marginBottom: '12px',
          }}
        >
          {QUICK_PROMPTS.map((prompt) => (
            <button
              key={prompt}
              onClick={() => sendCommand(prompt)}
              style={{
                padding: '6px 12px',
                borderRadius: '999px',
                background: 'var(--bg-elevated)',
                border: '1px solid var(--border)',
                color: 'var(--text-secondary)',
                fontSize: '0.78rem',
                cursor: 'pointer',
                transition: 'all 0.2s ease',
              }}
              onMouseEnter={(e) => {
                e.currentTarget.style.borderColor = 'var(--accent)';
                e.currentTarget.style.color = 'var(--text-primary)';
              }}
              onMouseLeave={(e) => {
                e.currentTarget.style.borderColor = 'var(--border)';
                e.currentTarget.style.color = 'var(--text-secondary)';
              }}
            >
              {prompt}
            </button>
          ))}
        </div>

        {/* Input bar */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendCommand();
          }}
          style={{
            display: 'flex',
            alignItems: 'center',
            gap: '10px',
            background: 'var(--bg-elevated)',
            border: '1px solid var(--border-hover)',
            borderRadius: '16px',
            padding: '8px 10px 8px 16px',
            boxShadow: '0 12px 36px rgba(0, 0, 0, 0.35)',
          }}
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder={listening ? 'Listening...' : 'Message FRIDAY or click the mic...'}
            style={{
              flex: 1,
              background: 'transparent',
              border: 'none',
              outline: 'none',
              color: 'var(--text-primary)',
              fontSize: '0.95rem',
              fontFamily: 'var(--sans)',
            }}
          />

          <button
            type="button"
            onClick={toggleMic}
            title={listening ? 'Stop listening' : 'Voice input'}
            style={{
              width: '38px',
              height: '38px',
              borderRadius: '12px',
              border: '1px solid var(--border)',
              background: listening ? 'var(--accent)' : 'var(--bg-card)',
              color: listening ? '#fff' : 'var(--text-secondary)',
              display: 'flex',
              alignItems: 'center',
              justifyContent: 'center',
              cursor: 'pointer',
              transition: 'all 0.2s ease',
            }}
          >
            {listening ? <MicOff size={17} /> : <Mic size={17} />}
          </button>

          <button
            type="submit"
            disabled={!input.trim() || loading}
            className="btn-primary"
            style={{
              padding: '9px 16px',
              borderRadius: '12px',
              opacity: !input.trim() || loading ? 0.5 : 1,
            }}
          >
            <Send size={15} />
          </button>
        </form>
      </div>
    </motion.div>
  );
}
