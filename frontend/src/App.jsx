import { useState, useEffect, useRef, lazy, Suspense } from 'react';
import { AnimatePresence } from 'framer-motion';
import { Bell, Moon, Star, Volume2, VolumeX, ArrowRight, ArrowLeft } from 'lucide-react';
import LandingPage from './components/LandingPage';
import Lightfall from './components/Lightfall';

const VoiceWorkspace = lazy(() => import('./components/VoiceWorkspace'));

const API_BASE = import.meta.env.VITE_API_URL || 'http://localhost:5000';

const HISTORY_CARDS = [
  { label: 'WEATHER', cmd: 'What is the weather?', pct: 82 },
  { label: 'FACTS', cmd: 'Tell me a fact', pct: 64 },
  { label: 'QUOTES', cmd: 'Give me a quote', pct: 75 },
  { label: 'ADVICE', cmd: 'Give me advice', pct: 50 },
  { label: 'STOCKS', cmd: 'Stock price of AAPL', pct: 88 },
  { label: 'CRYPTO', cmd: 'Crypto price of bitcoin', pct: 70 },
  { label: 'TIME', cmd: 'What is the current time?', pct: 95 },
  { label: 'MATH', cmd: 'Calculate 24 * 15', pct: 60 },
  { label: 'SYSTEM', cmd: 'System information', pct: 78 },
  { label: 'JOKES', cmd: 'Tell me a joke', pct: 90 },
];

export default function App() {
  const [view, setView] = useState('landing'); // 'landing' | 'dashboard'
  const [orbState, setOrbState] = useState('idle'); // 'idle' | 'listening' | 'processing' | 'speaking'
  const [transcript, setTranscript] = useState('Tap the microphone or pick a command');
  const [voiceOutput, setVoiceOutput] = useState(true);
  const [backendOnline, setBackendOnline] = useState(false);
  const [coords, setCoords] = useState(null);
  const [isDesktop, setIsDesktop] = useState(
    typeof window !== 'undefined' ? window.innerWidth >= 768 : true
  );

  useEffect(() => {
    const onResize = () => setIsDesktop(window.innerWidth >= 768);
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);
  const [activeResult, setActiveResult] = useState({
    title: 'FRIDAY Ready',
    category: 'Acoustic AI',
    response: 'Tap the glowing orb or select any module on the left to begin.',
  });
  const [messages, setMessages] = useState([]);

  const recognitionRef = useRef(null);

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((r) => r.json())
      .then((d) => setBackendOnline(d.status === 'healthy'))
      .catch(() => setBackendOnline(false));

    if ('geolocation' in navigator) {
      navigator.geolocation.getCurrentPosition(
        (pos) => setCoords({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
        () => { }
      );
    }
  }, []);

  const speak = (text) => {
    if (!voiceOutput || !('speechSynthesis' in window)) {
      setOrbState('idle');
      return;
    }
    window.speechSynthesis.cancel();
    const clean = text.replace(/[^\w\s.,!?'"-]/g, '');
    const utter = new SpeechSynthesisUtterance(clean);
    utter.rate = 1.05;
    utter.onstart = () => setOrbState('speaking');
    utter.onend = () => setOrbState('idle');
    utter.onerror = () => setOrbState('idle');
    window.speechSynthesis.speak(utter);
  };

  const handleCommand = async (raw, categoryLabel = 'Voice Command') => {
    const cmd = (raw ?? '').trim();
    if (!cmd) return;

    setTranscript(cmd);
    setOrbState('processing');

    try {
      const res = await fetch(`${API_BASE}/api/process_command`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          command: cmd,
          timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
          coords,
        }),
      });
      if (res.status === 429) {
        const rateMsg = 'Too many requests. Please wait a minute and try again.';
        setActiveResult({ title: cmd, category: 'Rate Limit', response: rateMsg });
        setMessages((prev) => [
          {
            id: Date.now(),
            cmd,
            reply: rateMsg,
            time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
          },
          ...prev.slice(0, 7),
        ]);
        setOrbState('idle');
        return;
      }

      const data = await res.json();
      let reply = data.success ? data.response : data.error || 'Command failed.';

      const readStore = (key) => {
        try {
          return JSON.parse(localStorage.getItem(key) || '[]');
        } catch {
          return [];
        }
      };
      const writeStore = (key, items) => {
        try {
          localStorage.setItem(key, JSON.stringify(items.slice(0, 200)));
        } catch {
          // Ignore quota/private-mode errors
        }
      };

      if (data.action?.type === 'open_url' && data.action.url) {
        window.open(data.action.url, '_blank', 'noopener,noreferrer');
      } else if (data.action?.type === 'reminder' && data.action.seconds > 0) {
        setTimeout(() => {
          alert(`⏰ Reminder: ${data.action.task}`);
        }, data.action.seconds * 1000);
      } else if (data.action?.type === 'save_note') {
        const notes = readStore('friday_notes');
        notes.unshift({ title: data.action.title, content: data.action.content, at: Date.now() });
        writeStore('friday_notes', notes);
      } else if (data.action?.type === 'list_notes') {
        const notes = readStore('friday_notes');
        reply = notes.length
          ? '📝 Your Notes:\n' + notes.map((n, i) => `${i + 1}. ${n.content}`).join('\n')
          : 'You have no saved notes yet.';
      } else if (data.action?.type === 'add_task') {
        const tasks = readStore('friday_tasks');
        tasks.unshift({ task: data.action.task, done: false, at: Date.now() });
        writeStore('friday_tasks', tasks);
      } else if (data.action?.type === 'list_tasks') {
        const tasks = readStore('friday_tasks');
        reply = tasks.length
          ? '✅ Your Tasks:\n' + tasks.map((t, i) => `${i + 1}. ${t.task}`).join('\n')
          : 'You have no tasks yet.';
      } else if (data.action?.type === 'complete_task' || data.action?.type === 'delete_task') {
        const tasks = readStore('friday_tasks');
        const idx = data.action.index - 1;
        if (idx >= 0 && idx < tasks.length) {
          tasks.splice(idx, 1);
          writeStore('friday_tasks', tasks);
        } else {
          reply = `No task ${data.action.index}.`;
        }
      }

      setActiveResult({ title: cmd, category: categoryLabel, response: reply });
      setMessages((prev) => [
        {
          id: Date.now(),
          cmd,
          reply,
          time: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
        },
        ...prev.slice(0, 7),
      ]);
      speak(reply);
    } catch {
      setActiveResult({
        title: cmd,
        category: 'Connection Error',
        response: 'Cannot reach FRIDAY backend on port 5000. Make sure `python app.py` is running.',
      });
      setOrbState('idle');
    }
  };

  const launchWithPrompt = (promptText = '') => {
    setView('dashboard');
    window.scrollTo({ top: 0, behavior: 'smooth' });
    if (promptText.trim()) {
      setTimeout(() => handleCommand(promptText, 'Quick Launch'), 150);
    }
  };

  const toggleVoice = () => {
    if (orbState === 'speaking') {
      window.speechSynthesis?.cancel();
      setOrbState('idle');
      return;
    }

    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      alert('Voice recognition requires Chrome or Edge.');
      return;
    }

    if (orbState === 'listening' && recognitionRef.current) {
      recognitionRef.current.stop();
      setOrbState('idle');
      return;
    }

    const rec = new SpeechRecognition();
    rec.lang = 'en-US';
    rec.interimResults = true;

    rec.onstart = () => {
      setOrbState('listening');
      setTranscript('Listening...');
    };

    rec.onresult = (e) => {
      const current = Array.from(e.results)
        .map((r) => r[0].transcript)
        .join('');
      setTranscript(current);
      if (e.results[0].isFinal) {
        handleCommand(current, 'Voice Input');
      }
    };

    rec.onerror = () => setOrbState('idle');
    rec.onend = () => {
      setOrbState((prev) => (prev === 'listening' ? 'idle' : prev));
    };

    recognitionRef.current = rec;
    rec.start();
  };

  return (
    <div
      style={{
        position: 'relative',
        minHeight: '100vh',
        background: 'radial-gradient(circle at 50% 45%, #1d1f3a 0%, #121324 55%, #0c0d1a 100%)',
        color: '#f1f5f9',
        display: 'flex',
        flexDirection: 'column',
        padding: 'clamp(12px, 3vw, 24px) clamp(12px, 4vw, 32px)',
        fontFamily: "'Inter', sans-serif",
      }}
    >
      {/* Subtle Lightfall WebGL2 Background (adapted for desktop & mobile) */}
      <div
        style={{
          position: 'fixed',
          top: 0,
          left: 0,
          width: '100%',
          height: '100dvh',
          zIndex: 0,
          pointerEvents: 'none',
        }}
      >
        <Lightfall
          colors={['#22d3ee', '#d97757', '#ffffff']}
          backgroundColor="#121324"
          speed={0.3}
          streakCount={3}
          streakWidth={isDesktop ? 0.75 : 0.65}
          zoom={isDesktop ? 3 : 2.2}
          twinkle={0.35}
          backgroundGlow={0.12}
          headGlow={0.6}
          bloom={0.35}
          opacity={0.45}
          fade={0.25}
          mouseInteraction={isDesktop}
          holdToWarp={false}
          intro
        />
      </div>

      {/* Top Header */}
      <header
        style={{
          position: 'relative',
          zIndex: 1,
          width: '100%',
          maxWidth: '1360px',
          margin: '0 auto 24px',
          display: 'flex',
          alignItems: 'center',
          justifyContent: 'space-between',
        }}
      >
        <div style={{ display: 'flex', alignItems: 'center', gap: '16px' }}>
          <div
            onClick={() => setView('landing')}
            style={{ fontSize: '1.15rem', fontWeight: 600, cursor: 'pointer' }}
          >
            <span style={{ color: '#22d3ee' }}>AI</span>{' '}
            <span style={{ color: '#f8fafc' }}>Assistance</span>
          </div>
          <span style={{ width: '1px', height: '18px', background: 'rgba(255,255,255,0.12)' }} />
          <div style={{ display: 'flex', alignItems: 'center', gap: '8px', fontSize: '0.85rem', color: '#cbd5e1' }}>
            <span
              style={{
                width: '8px',
                height: '8px',
                borderRadius: '50%',
                background: backendOnline ? '#4ade80' : '#f87171',
                boxShadow: backendOnline ? '0 0 8px #4ade80' : 'none',
              }}
            />
            <span>FRIDAY Core</span>
          </div>
        </div>

        <div style={{ display: 'flex', alignItems: 'center', gap: '18px', color: '#94a3b8' }}>
          {view === 'dashboard' ? (
            <>
              <button
                onClick={() => setVoiceOutput((v) => !v)}
                title={voiceOutput ? 'Mute voice' : 'Enable voice'}
                style={{ background: 'none', border: 'none', color: voiceOutput ? '#22d3ee' : '#64748b', cursor: 'pointer' }}
              >
                {voiceOutput ? <Volume2 size={18} /> : <VolumeX size={18} />}
              </button>
              <Bell size={18} style={{ cursor: 'pointer' }} />
              <Moon size={18} style={{ cursor: 'pointer' }} />
              <div
                style={{
                  display: 'flex',
                  alignItems: 'center',
                  gap: '6px',
                  color: '#fbbf24',
                  fontSize: '0.75rem',
                  fontWeight: 600,
                  letterSpacing: '0.06em',
                }}
              >
                <Star size={14} fill="#fbbf24" /> PREMIUM
              </div>
              <button
                onClick={() => setView('landing')}
                style={{
                  padding: '6px 12px',
                  borderRadius: '8px',
                  background: 'rgba(255,255,255,0.06)',
                  border: '1px solid rgba(255,255,255,0.1)',
                  color: '#f8fafc',
                  cursor: 'pointer',
                  display: 'flex',
                  alignItems: 'center',
                  gap: '5px',
                  fontSize: '0.8rem',
                }}
              >
                <ArrowLeft size={14} /> Home
              </button>
            </>
          ) : (
            <button
              onClick={() => launchWithPrompt('')}
              style={{
                padding: '8px 14px',
                borderRadius: '999px',
                border: 'none',
                background: '#f4f1ea',
                color: '#0e0e0d',
                fontWeight: 600,
                cursor: 'pointer',
                display: 'flex',
                alignItems: 'center',
                gap: '6px',
                fontSize: '0.82rem',
                whiteSpace: 'nowrap',
                flexShrink: 0,
              }}
            >
              Voice Cockpit <ArrowRight size={14} />
            </button>
          )}
        </div>
      </header>

      <AnimatePresence mode="wait">
        {view === 'landing' ? (
          <LandingPage capabilities={HISTORY_CARDS} onLaunch={launchWithPrompt} />
        ) : (
          <Suspense fallback={null}>
            <VoiceWorkspace
              historyCards={HISTORY_CARDS}
              orbState={orbState}
              transcript={transcript}
              activeResult={activeResult}
              messages={messages}
              onCommand={handleCommand}
              onToggleVoice={toggleVoice}
              onGoHome={() => setView('landing')}
            />
          </Suspense>
        )}
      </AnimatePresence>
    </div>
  );
}
