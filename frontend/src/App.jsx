import { useState, useEffect, useRef, lazy, Suspense } from 'react';
import Lenis from 'lenis';
import { AnimatePresence, motion } from 'framer-motion';
import { Volume2, VolumeX, ArrowRight, ArrowLeft, Layers } from 'lucide-react';
import LandingPage from './components/LandingPage';
import WorkspaceDrawer from './components/WorkspaceDrawer';
import { attachHudAudioChain } from './utils/hudAudioEngine';
import { blobToBase64, startVadVoiceCapture } from './utils/voiceRecorder';
import { GaplessAudioPlayer, DuplexMicSession } from './utils/duplexAudio';
import { DuplexSessionClient } from './utils/duplexClient';

const VoiceWorkspace = lazy(() => import('./components/VoiceWorkspace'));

const API_BASE = (import.meta.env.VITE_API_URL || '').replace(/\/+$/, '');

const HISTORY_CARDS = [
  { label: 'WEATHER', cmd: 'What is the weather?' },
  { label: 'FACTS', cmd: 'Tell me a fact' },
  { label: 'QUOTES', cmd: 'Give me a quote' },
  { label: 'ADVICE', cmd: 'Give me advice' },
  { label: 'STOCKS', cmd: 'Stock price of AAPL' },
  { label: 'CRYPTO', cmd: 'Crypto price of bitcoin' },
  { label: 'TIME', cmd: 'What is the current time?' },
  { label: 'MATH', cmd: 'Calculate 24 * 15' },
  { label: 'NEWS', cmd: 'Latest tech news' },
  { label: 'JOKES', cmd: 'Tell me a joke' },
];

export default function App() {
  const [view, setView] = useState('landing');
  const [themeMode, setThemeMode] = useState('moody');
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false); // 'moody' | 'autumn'
  const [orbState, setOrbState] = useState('idle');
  const [audioLevel, setAudioLevel] = useState(0);
  const [transcript, setTranscript] = useState('Tap the microphone or pick a command');
  const [voiceOutput, setVoiceOutput] = useState(true);
  const [duplexEnabled, setDuplexEnabled] = useState(false);
  const [duplexConnected, setDuplexConnected] = useState(false);
  const [duplexMuted, setDuplexMuted] = useState(false);
  const [backendOnline, setBackendOnline] = useState(false);
  const [aiEnabled, setAiEnabled] = useState(false);
  const [selectedModel, setSelectedModel] = useState('auto');
  const [conversationId, setConversationId] = useState(null);
  const [activeTool, setActiveTool] = useState('');
  const [coords, setCoords] = useState(null);
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [token, setToken] = useState(() => localStorage.getItem('friday_token') || '');
  const [user, setUser] = useState(null);
  const [notes, setNotes] = useState([]);
  const [tasks, setTasks] = useState([]);
  const [memories, setMemories] = useState([]);
  const [preferences, setPreferences] = useState({
    address_as: 'Sir',
    persona_mode: 'friday_classic',
    home_city: '',
    voice_name: 'Charon',
    voice_rate: 1.0,
    voice_pitch: 0.94,
  });
  const [personaModes, setPersonaModes] = useState([]);
  const [voiceProfiles, setVoiceProfiles] = useState([]);
  const [isDesktop, setIsDesktop] = useState(
    typeof window !== 'undefined' ? window.innerWidth >= 900 : true
  );
  const [activeResult, setActiveResult] = useState({
    title: 'FRIDAY Ready',
    category: 'Acoustic AI',
    response: 'Tap the glowing orb or select any module on the left to begin.',
  });
  const [messages, setMessages] = useState([]);

  const recognitionRef = useRef(null);
  const vadCaptureRef = useRef(null);
  const interimTextRef = useRef('');
  const ttsAudioRef = useRef(null);
  const ttsAbortRef = useRef(null);
  const ttsUrlRef = useRef(null);
  const ttsQueueRef = useRef([]);
  const ttsPlayingRef = useRef(false);
  const ttsSessionRef = useRef(0);
  const duplexWsRef = useRef(null);
  const duplexMicRef = useRef(null);
  const gaplessPlayerRef = useRef(null);
  const duplexTurnMapRef = useRef(new Map());
  const currentTurnIdRef = useRef(null);
  const audioLevelRef = useRef(0);
  const duplexEnabledRef = useRef(false);
  const orbStateRef = useRef('idle');
  const selectedModelRef = useRef('auto');
  const conversationIdRef = useRef(null);
  const coordsRef = useRef(null);
  const voiceOutputRef = useRef(true);
  const preferencesRef = useRef(preferences);

  useEffect(() => {
    duplexEnabledRef.current = duplexEnabled;
    orbStateRef.current = orbState;
    selectedModelRef.current = selectedModel;
    conversationIdRef.current = conversationId;
    coordsRef.current = coords;
    voiceOutputRef.current = voiceOutput;
    preferencesRef.current = preferences;
  }, [duplexEnabled, orbState, selectedModel, conversationId, coords, voiceOutput, preferences]);

  useEffect(() => {
    if (view !== 'landing') return undefined;
    const lenis = new Lenis({ duration: 1.15, smoothWheel: true });
    let rafId = 0;
    const raf = (time) => {
      lenis.raf(time);
      rafId = requestAnimationFrame(raf);
    };
    rafId = requestAnimationFrame(raf);
    return () => {
      cancelAnimationFrame(rafId);
      lenis.destroy();
    };
  }, [view]);

  useEffect(() => {
    const onResize = () => setIsDesktop(window.innerWidth >= 900);
    window.addEventListener('resize', onResize);
    return () => window.removeEventListener('resize', onResize);
  }, []);

  const authHeaders = (extra = {}) => {
    const h = { ...extra };
    if (token) h.Authorization = `Bearer ${token}`;
    return h;
  };

  const syncWorkspaceData = async () => {
    try {
      const [nRes, tRes, mRes, pRes] = await Promise.all([
        fetch(`${API_BASE}/api/notes`, { headers: authHeaders() }),
        fetch(`${API_BASE}/api/tasks`, { headers: authHeaders() }),
        fetch(`${API_BASE}/api/memories`, { headers: authHeaders() }),
        fetch(`${API_BASE}/api/preferences`, { headers: authHeaders() }),
      ]);
      if (nRes.ok) setNotes((await nRes.json()).notes || []);
      if (tRes.ok) setTasks((await tRes.json()).tasks || []);
      if (mRes.ok) setMemories((await mRes.json()).memories || []);
      if (pRes.ok) {
        const pData = await pRes.json();
        if (pData.preferences) setPreferences(pData.preferences);
        if (pData.modes) setPersonaModes(pData.modes);
        if (pData.voices) setVoiceProfiles(pData.voices);
      }
    } catch {
      // Ignore if backend is offline
    }
  };

  useEffect(() => {
    fetch(`${API_BASE}/api/health`)
      .then((r) => r.json())
      .then((d) => {
        setBackendOnline(d.status === 'healthy');
        setAiEnabled(Boolean(d.ai_enabled));
      })
      .catch(() => setBackendOnline(false));

    if (token) {
      fetch(`${API_BASE}/api/auth/me`, { headers: authHeaders() })
        .then((r) => (r.ok ? r.json() : null))
        .then((d) => {
          if (d?.user) setUser(d.user);
        })
        .catch(() => { });
    }

    syncWorkspaceData();

    if ('geolocation' in navigator) {
      navigator.geolocation.getCurrentPosition(
        (pos) => setCoords({ lat: pos.coords.latitude, lon: pos.coords.longitude }),
        () => { }
      );
    }
  }, [token]);

  const cleanForSpeech = (text) =>
    String(text || '')
      .replace(/```[\s\S]*?```/g, ' Code block omitted. ')
      .replace(/\|[-:\s|]+\|/g, ' ')
      .replace(/\|/g, ', ')
      .replace(/\[([^\]]+)\]\([^)]+\)/g, '$1')
      .replace(/https?:\/\/\S+/g, '')
      .replace(/[*_`#>]/g, '')
      .replace(/\s+/g, ' ')
      .trim();

  const pickRefinedVoice = () => {
    const voices = window.speechSynthesis.getVoices?.() || [];
    const preferred = [
      'Google UK English Male',
      'Daniel',
      'Arthur',
      'Ryan',
      'Libby',
      'Google UK English Female',
    ];
    for (const name of preferred) {
      const found = voices.find((v) => v.name.includes(name));
      if (found) return found;
    }
    return voices.find((v) => v.lang?.toLowerCase().startsWith('en-gb')) || voices.find((v) => v.lang?.startsWith('en')) || null;
  };

  const stopSpeaking = () => {
    ttsSessionRef.current += 1;
    ttsQueueRef.current = [];
    ttsPlayingRef.current = false;
    ttsAbortRef.current?.abort();
    ttsAbortRef.current = null;
    if (ttsAudioRef.current) {
      ttsAudioRef.current.pause();
      ttsAudioRef.current = null;
    }
    if (ttsUrlRef.current) {
      URL.revokeObjectURL(ttsUrlRef.current);
      ttsUrlRef.current = null;
    }
    gaplessPlayerRef.current?.stopAll();
    window.speechSynthesis?.cancel();
  };

  useEffect(() => {
    gaplessPlayerRef.current?.setRate(preferences?.voice_rate || 1.0);
  }, [preferences?.voice_rate]);

  useEffect(() => {
    duplexMicRef.current?.setAssistantSpeaking(orbState === 'speaking');
  }, [orbState]);

  useEffect(() => {
    if (!voiceOutput) {
      gaplessPlayerRef.current?.stopAll();
      stopSpeaking();
    }
  }, [voiceOutput]);

  useEffect(() => {
    return () => {
      duplexMicRef.current?.close();
      duplexWsRef.current?.close();
      gaplessPlayerRef.current?.close();
    };
  }, []);

  const speakBrowserFallback = (clean) => {
    if (!('speechSynthesis' in window) || !clean) {
      setOrbState('idle');
      return;
    }
    const utter = new SpeechSynthesisUtterance(clean);
    const voice = pickRefinedVoice();
    if (voice) utter.voice = voice;
    utter.rate = Number(preferences?.voice_rate) || 1.02;
    utter.pitch = Number(preferences?.voice_pitch) || 0.94;
    utter.onstart = () => setOrbState('speaking');
    utter.onend = () => setOrbState('idle');
    utter.onerror = () => setOrbState('idle');
    window.speechSynthesis.speak(utter);
  };

  const fetchAudioBlobUrl = async (sentence, voiceOverride, signal) => {
    const res = await fetch(`${API_BASE}/api/audio/stream`, {
      method: 'POST',
      headers: authHeaders({ 'Content-Type': 'application/json' }),
      body: JSON.stringify({
        text: sentence,
        voice_name: voiceOverride || preferences?.voice_name || 'Charon',
      }),
      signal,
    });
    if (!res.ok) throw new Error('Neural TTS unavailable');
    const blob = await res.blob();
    if (!blob.size) throw new Error('Empty audio');
    return URL.createObjectURL(blob);
  };

  const drainSpeechQueue = async (sessionId) => {
    if (ttsPlayingRef.current) return;
    ttsPlayingRef.current = true;
    try {
      while (ttsQueueRef.current.length > 0 && ttsSessionRef.current === sessionId) {
        const job = ttsQueueRef.current.shift();
        setOrbState('speaking');
        let url;
        try {
          url = await job.promise;
        } catch (err) {
          if (err?.name === 'AbortError' || ttsSessionRef.current !== sessionId) break;
          speakBrowserFallback(job.text);
          return;
        }
        if (ttsSessionRef.current !== sessionId) {
          URL.revokeObjectURL(url);
          break;
        }
        await new Promise((resolve) => {
          ttsUrlRef.current = url;
          const audio = new Audio(url);
          audio.playbackRate = Number(preferences?.voice_rate) || 1.0;
          audio.preservesPitch = true;
          const detachFx = attachHudAudioChain(audio);
          ttsAudioRef.current = audio;
          const finish = () => {
            detachFx?.();
            if (ttsUrlRef.current === url) {
              URL.revokeObjectURL(url);
              ttsUrlRef.current = null;
            }
            if (ttsAudioRef.current === audio) ttsAudioRef.current = null;
            resolve();
          };
          audio.onended = finish;
          audio.onerror = finish;
          audio.play().catch(finish);
        });
      }
    } finally {
      ttsPlayingRef.current = false;
      if (ttsSessionRef.current === sessionId) {
        setOrbState((prev) => (prev === 'speaking' ? 'idle' : prev));
      }
    }
  };

  const enqueueSpeechChunk = (rawChunk, sessionId, voiceOverride = null) => {
    if (!voiceOutput || ttsSessionRef.current !== sessionId) return;
    const clean = cleanForSpeech(rawChunk);
    if (!clean) return;
    if (!ttsAbortRef.current) {
      ttsAbortRef.current = new AbortController();
    }
    const signal = ttsAbortRef.current.signal;
    const promise = fetchAudioBlobUrl(clean, voiceOverride, signal);
    ttsQueueRef.current.push({ text: clean, promise });
    drainSpeechQueue(sessionId);
  };

  const speak = async (text, overrideVoice = null) => {
    stopSpeaking();
    if (!voiceOutput || !text) {
      setOrbState('idle');
      return;
    }
    const sessionId = ttsSessionRef.current;
    enqueueSpeechChunk(text, sessionId, overrideVoice);
  };

  const applyClientAction = (action, fallbackReply) => {
    let reply = fallbackReply;
    if (!action) return reply;

    if (action.requires_confirmation) {
      const ok = window.confirm(`Allow FRIDAY to run ${action.type}?`);
      if (!ok) return 'Action cancelled.';
    }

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
        // Ignore quota errors
      }
    };

    if (action.type === 'open_url' && action.url) {
      try {
        const parsed = new URL(action.url);
        if (parsed.protocol === 'https:' || parsed.protocol === 'http:') {
          window.open(parsed.toString(), '_blank', 'noopener,noreferrer');
        }
      } catch {
        // Ignore invalid URLs
      }
    } else if (action.type === 'reminder' && action.seconds > 0) {
      setTimeout(() => alert(`â° Reminder: ${action.task}`), action.seconds * 1000);
    } else if (action.type === 'save_note') {
      const items = readStore('friday_notes');
      items.unshift({ title: action.title, content: action.content, at: Date.now() });
      writeStore('friday_notes', items);
      syncWorkspaceData();
    } else if (action.type === 'sync_notes' || action.type === 'sync_tasks' || action.type === 'sync_preferences') {
      syncWorkspaceData();
    } else if (action.type === 'add_task') {
      const items = readStore('friday_tasks');
      items.unshift({ task: action.task, done: false, at: Date.now() });
      writeStore('friday_tasks', items);
      syncWorkspaceData();
    } else if (action.type === 'complete_task') {
      const items = readStore('friday_tasks');
      const idx = action.index - 1;
      if (idx >= 0 && idx < items.length) {
        items[idx].done = true;
        writeStore('friday_tasks', items);
      }
      syncWorkspaceData();
    } else if (action.type === 'delete_task') {
      const items = readStore('friday_tasks');
      const idx = action.index - 1;
      if (idx >= 0 && idx < items.length) {
        items.splice(idx, 1);
        writeStore('friday_tasks', items);
      }
      syncWorkspaceData();
    }
    return reply;
  };

  const ensureGaplessPlayer = () => {
    if (!gaplessPlayerRef.current) {
      gaplessPlayerRef.current = new GaplessAudioPlayer({
        onSpeakingChange: (speaking) => {
          duplexMicRef.current?.setAssistantSpeaking(speaking);
          if (speaking) {
            setOrbState('speaking');
          } else {
            setAudioLevel(0);
            audioLevelRef.current = 0;
            setOrbState((prev) => {
              if (prev === 'processing' || prev === 'transcribing') return prev;
              return duplexEnabledRef.current ? 'listening' : 'idle';
            });
          }
        },
        onPlaybackLevel: (lvl) => {
          if (orbStateRef.current === 'speaking') {
            audioLevelRef.current = lvl;
          }
        },
      });
    }
    gaplessPlayerRef.current.setRate(preferencesRef.current?.voice_rate || 1.0);
    return gaplessPlayerRef.current;
  };

  const stopDuplexSession = () => {
    duplexMicRef.current?.close();
    duplexMicRef.current = null;
    duplexWsRef.current?.close();
    duplexWsRef.current = null;
    gaplessPlayerRef.current?.stopAll();
    currentTurnIdRef.current = null;
    duplexTurnMapRef.current.clear();
    setDuplexEnabled(false);
    setDuplexConnected(false);
    setDuplexMuted(false);
    setAudioLevel(0);
    audioLevelRef.current = 0;
    setActiveTool('');
    setOrbState('idle');
  };

  const toggleDuplexMute = () => {
    if (!duplexMicRef.current) return;
    const nextMuted = !duplexMuted;
    duplexMicRef.current.setPaused(nextMuted);
    setDuplexMuted(nextMuted);
    audioLevelRef.current = 0;
    setTranscript(nextMuted ? 'Microphone muted' : 'Microphone unmuted â€” speak anytime');
  };

  const interruptDuplexTurn = () => {
    gaplessPlayerRef.current?.stopAll();
    duplexWsRef.current?.sendBargeIn();
    stopSpeaking();
    setActiveTool('');
    audioLevelRef.current = 0;
    setOrbState(duplexEnabledRef.current ? 'listening' : 'idle');
    setTranscript('Interrupted â€” listening...');
  };

  const upsertDuplexTurnMessage = (turnId, promptText) => {
    if (duplexTurnMapRef.current.has(turnId)) {
      return duplexTurnMapRef.current.get(turnId);
    }
    const msgId = Date.now() + Math.floor(Math.random() * 1000);
    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    const entry = { msgId, cmd: promptText || 'Voice Input', streamed: '' };
    duplexTurnMapRef.current.set(turnId, entry);
    setMessages((prev) => [
      { id: msgId, cmd: entry.cmd, reply: '', time: timeStr, model: selectedModelRef.current },
      ...prev.slice(0, 19),
    ]);
    return entry;
  };

  const handleDuplexEvent = (ev) => {
    if (!ev || typeof ev !== 'object') return;

    if ((ev.type === 'ready' || ev.type === 'pong') && Array.isArray(ev.due_reminders) && ev.due_reminders.length > 0) {
      const text = ev.due_reminders.map((r) => `Reminder: ${r.task}`).join(' Â· ');
      setTranscript(text);
    }

    const turnId = ev.turn_id || null;
    if (turnId && currentTurnIdRef.current && turnId !== currentTurnIdRef.current) {
      return;
    }

    if (ev.type === 'transcript') {
      const spoken = (ev.text || '').trim();
      if (!spoken) {
        setTranscript('Listening... (background noise ignored)');
        return;
      }
      setTranscript(spoken);
      upsertDuplexTurnMessage(turnId, spoken);
      return;
    }

    if (ev.type === 'turn_state') {
      if (ev.state === 'transcribing') setOrbState('transcribing');
      else if (ev.state === 'thinking') setOrbState('processing');
      else if (ev.state === 'speaking') setOrbState('speaking');
      else if (ev.state === 'idle' && !gaplessPlayerRef.current?.isSpeaking) {
        setOrbState(duplexEnabledRef.current ? 'listening' : 'idle');
      }
      return;
    }

    if (ev.type === 'token' && ev.text && turnId) {
      const entry = duplexTurnMapRef.current.get(turnId);
      if (entry) {
        entry.streamed += ev.text;
        const snapshot = entry.streamed;
        setMessages((prev) => prev.map((m) => (m.id === entry.msgId ? { ...m, reply: snapshot } : m)));
      }
      return;
    }

    if (ev.type === 'tool_call') {
      setActiveTool(ev.name || 'tool');
      return;
    }

    if (ev.type === 'tool_result') {
      setActiveTool('');
      return;
    }

    if (ev.type === 'audio_chunk' && ev.audio_base64) {
      if (voiceOutputRef.current) {
        ensureGaplessPlayer().enqueueBase64(ev.audio_base64, turnId);
      }
      return;
    }

    if (ev.type === 'done') {
      setActiveTool('');
      const entry = turnId ? duplexTurnMapRef.current.get(turnId) : null;
      const finalReply = applyClientAction(ev.action, ev.reply || entry?.streamed || 'Done.');
      if (ev.conversation_id) setConversationId(ev.conversation_id);
      if (entry) {
        setMessages((prev) =>
          prev.map((m) =>
            m.id === entry.msgId
              ? {
                ...m,
                reply: finalReply,
                model: ev.model || m.model,
                generatedImage:
                  ev.action?.type === 'generated_image'
                    ? `data:${ev.action.mime_type || 'image/png'};base64,${ev.action.data_base64}`
                    : m.generatedImage,
              }
              : m
          )
        );
        setActiveResult({ title: entry.cmd, category: 'Full Duplex', response: finalReply });
      }
      if (!voiceOutputRef.current && !gaplessPlayerRef.current?.isSpeaking) {
        setOrbState(duplexEnabledRef.current ? 'listening' : 'idle');
      }
      return;
    }

    if (ev.type === 'interrupted') {
      setActiveTool('');
      gaplessPlayerRef.current?.stopAll();
      setOrbState(duplexEnabledRef.current ? 'listening' : 'idle');
      return;
    }

    if (ev.type === 'error') {
      setActiveTool('');
      const errText = ev.error || 'Full-duplex turn failed.';
      const entry = turnId ? duplexTurnMapRef.current.get(turnId) : null;
      if (entry) {
        setMessages((prev) => prev.map((m) => (m.id === entry.msgId ? { ...m, reply: errText } : m)));
      }
      setTranscript(errText);
      setOrbState(duplexEnabledRef.current ? 'listening' : 'idle');
    }
  };

  const toggleDuplex = async () => {
    if (duplexEnabledRef.current) {
      stopDuplexSession();
      setTranscript('Live duplex paused â€” tap orb or Live Duplex to resume.');
      return;
    }

    stopActiveVoiceCapture(true);
    stopSpeaking();

    const player = ensureGaplessPlayer();
    await player.unlock();

    const wsClient = new DuplexSessionClient({
      apiBase: API_BASE,
      token,
      onEvent: handleDuplexEvent,
      onConnectionChange: (connected) => setDuplexConnected(connected),
    });
    wsClient.connect();
    duplexWsRef.current = wsClient;

    const mic = new DuplexMicSession({
      onLevel: (lvl) => {
        if (orbStateRef.current !== 'speaking') {
          audioLevelRef.current = lvl;
        }
      },
      onSpeechStart: () => {
        if (orbStateRef.current !== 'processing' && orbStateRef.current !== 'transcribing') {
          setOrbState('listening');
          setTranscript('Hearing you...');
        }
      },
      onBargeIn: () => {
        gaplessPlayerRef.current?.stopAll();
        duplexWsRef.current?.sendBargeIn();
        setActiveTool('');
        setOrbState('listening');
        setTranscript('Interrupted â€” listening...');
      },
      onUtterance: ({ audioBase64, filename, mimeType }) => {
        if (!duplexWsRef.current?.isOpen()) {
          setTranscript('Reconnecting full-duplex link...');
          duplexWsRef.current?.connect();
          return;
        }
        const turnId = `turn-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
        currentTurnIdRef.current = turnId;
        gaplessPlayerRef.current?.stopAll(turnId);
        setOrbState('transcribing');
        setTranscript('Transcribing...');
        duplexWsRef.current.sendAudioTurn({
          turnId,
          audioBase64,
          filename,
          mimeType,
          conversationId: conversationIdRef.current,
          model: selectedModelRef.current,
          coords: coordsRef.current,
          speak: voiceOutputRef.current,
          voiceName: preferencesRef.current?.voice_name || 'Charon',
        });
      },
    });

    try {
      await mic.start();
      duplexMicRef.current = mic;
      setDuplexEnabled(true);
      setOrbState('listening');
      setTranscript('Live Duplex active â€” speak anytime, interrupt freely.');
    } catch (err) {
      wsClient.close();
      duplexWsRef.current = null;
      setDuplexEnabled(false);
      setDuplexConnected(false);
      setOrbState('idle');
      setTranscript(
        err?.name === 'NotAllowedError' || err?.name === 'PermissionDeniedError'
          ? 'Microphone permission denied. Allow mic access in browser settings.'
          : err?.message || 'Could not start Live Duplex microphone.'
      );
    }
  };

  const handleCommand = async (raw, categoryLabel = 'Voice Command', images = []) => {
    const cmd = (raw ?? '').trim();
    if (!cmd && images.length === 0) return;

    if (duplexEnabledRef.current && duplexWsRef.current?.isOpen()) {
      const turnId = `turn-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`;
      currentTurnIdRef.current = turnId;
      gaplessPlayerRef.current?.stopAll(turnId);
      setTranscript(cmd || 'Analyzing image...');
      setOrbState('processing');
      setActiveTool('');
      upsertDuplexTurnMessage(turnId, cmd || '[Image attachment]');
      duplexWsRef.current.sendTextTurn({
        turnId,
        command: cmd,
        conversationId: conversationIdRef.current,
        model: selectedModelRef.current,
        coords: coordsRef.current,
        images,
        speak: voiceOutputRef.current,
        voiceName: preferencesRef.current?.voice_name || 'Charon',
      });
      return;
    }

    const msgId = Date.now();
    const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
    setTranscript(cmd || 'Analyzing image...');
    setOrbState('processing');
    setActiveTool('');

    setMessages((prev) => [
      { id: msgId, cmd: cmd || '[Image attachment]', reply: '', time: timeStr, model: selectedModel },
      ...prev.slice(0, 19),
    ]);

    const payload = {
      command: cmd,
      conversation_id: conversationId,
      model: selectedModel,
      platform: 'web',
      timezone: Intl.DateTimeFormat().resolvedOptions().timeZone,
      coords,
      capabilities: ['open_url', 'reminder', 'sync_notes', 'sync_tasks'],
      images,
    };

    try {
      const res = await fetch(`${API_BASE}/api/chat/stream`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(payload),
      });

      if (res.status === 401) {
        localStorage.removeItem('friday_token');
        setToken('');
        setUser(null);
        const authMsg = 'Session expired. Cleared stale tokenâ€”please resend your message.';
        setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, reply: authMsg } : m)));
        setOrbState('idle');
        return;
      }

      if (res.status === 429) {
        const rateMsg = 'Too many requests. Please wait a minute and try again.';
        setActiveResult({ title: cmd, category: 'Rate Limit', response: rateMsg });
        setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, reply: rateMsg } : m)));
        setOrbState('idle');
        return;
      }

      if (res.ok && res.headers.get('content-type')?.includes('text/event-stream') && res.body) {
        stopSpeaking();
        const reader = res.body.getReader();
        const decoder = new TextDecoder();
        let buffer = '';
        let streamedText = '';
        let spokenPrefixLen = 0;
        let finalEvent = null;

        while (true) {
          const { done, value } = await reader.read();
          if (done) break;
          buffer += decoder.decode(value, { stream: true });
          const lines = buffer.split('\n');
          buffer = lines.pop() || '';
          for (const line of lines) {
            if (!line.startsWith('data:')) continue;
            const rawJson = line.slice(5).trim();
            if (!rawJson) continue;
            try {
              const ev = JSON.parse(rawJson);
              if (ev.type === 'token' && ev.text) {
                streamedText += ev.text;
                setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, reply: streamedText } : m)));
                if (spokenPrefixLen === 0) {
                  const m = streamedText.match(/^(.{20,}?[.!?])(?:\s|$)/);
                  if (m) {
                    spokenPrefixLen = m[1].length;
                    speak(m[1]);
                  }
                }
              } else if (ev.type === 'tool_call') {
                setActiveTool(ev.name || 'tool');
              } else if (ev.type === 'tool_result') {
                setActiveTool('');
              } else if (ev.type === 'done') {
                finalEvent = ev;
              }
            } catch {
              // Ignore malformed SSE chunk
            }
          }
        }

        const finalReply = applyClientAction(
          finalEvent?.action,
          finalEvent?.reply || streamedText || 'Done.'
        );
        if (finalEvent?.conversation_id) setConversationId(finalEvent.conversation_id);
        setMessages((prev) =>
          prev.map((m) =>
            m.id === msgId
              ? {
                ...m,
                reply: finalReply,
                model: finalEvent?.model || m.model,
                generatedImage:
                  finalEvent?.action?.type === 'generated_image'
                    ? `data:${finalEvent.action.mime_type || 'image/png'};base64,${finalEvent.action.data_base64}`
                    : m.generatedImage,
              }
              : m
          )
        );
        setActiveResult({ title: cmd, category: categoryLabel, response: finalReply });
        setActiveTool('');
        const remainingToSpeak = spokenPrefixLen > 0 ? finalReply.slice(spokenPrefixLen).trim() : finalReply;
        if (remainingToSpeak) speak(remainingToSpeak);
        return;
      }

      // Legacy JSON fallback
      const fallbackRes = await fetch(`${API_BASE}/api/process_command`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify(payload),
      });
      const data = await fallbackRes.json().catch(() => ({}));
      const reply = applyClientAction(
        data.action,
        data.success
          ? data.response
          : data.error || data.detail || data.message || `Request failed (HTTP ${fallbackRes.status}).`
      );
      if (data.conversation_id) setConversationId(data.conversation_id);
      setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, reply, model: data.model || m.model } : m)));
      setActiveResult({ title: cmd, category: categoryLabel, response: reply });
      speak(reply);
    } catch {
      const errReply = `Cannot reach FRIDAY backend. Start \`.venv/bin/uvicorn backend.main:app --port 8080\`.`;
      setMessages((prev) => prev.map((m) => (m.id === msgId ? { ...m, reply: errReply } : m)));
      setActiveResult({ title: cmd, category: 'Connection Error', response: errReply });
      setOrbState('idle');
    }
  };

  const runBriefing = async () => {
    setOrbState('processing');
    const tz = Intl.DateTimeFormat().resolvedOptions().timeZone;
    const params = new URLSearchParams({ timezone: tz });
    if (coords?.lat != null && coords?.lon != null) {
      params.set('lat', String(coords.lat));
      params.set('lon', String(coords.lon));
    }
    try {
      const res = await fetch(`${API_BASE}/api/briefing?${params.toString()}`, { headers: authHeaders() });
      const data = await res.json();
      const reply = data.briefing || 'All primary systems are nominal.';
      const timeStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      setMessages((prev) => [
        { id: Date.now(), cmd: 'Status Briefing', reply, time: timeStr, model: 'telemetry' },
        ...prev.slice(0, 19),
      ]);
      setActiveResult({ title: 'Status Briefing', category: 'Situational Telemetry', response: reply });
      speak(reply);
    } catch {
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

  const startWebSpeechFallback = () => {
    const SpeechRecognition = window.SpeechRecognition || window.webkitSpeechRecognition;
    if (!SpeechRecognition) {
      setTranscript('Microphone recording failed and browser speech API is unavailable.');
      setOrbState('idle');
      return;
    }

    const rec = new SpeechRecognition();
    rec.lang = navigator.language || 'en-US';
    rec.interimResults = true;
    rec.continuous = false;

    let finalTranscript = '';
    let submitted = false;
    interimTextRef.current = '';

    const submitOnce = (text) => {
      const clean = (text || '').trim();
      if (submitted || !clean) return;
      submitted = true;
      handleCommand(clean, 'Voice Input');
    };

    rec.onstart = () => {
      setOrbState('listening');
      setTranscript('Listening...');
    };

    rec.onresult = (e) => {
      let interim = '';
      let finals = '';
      for (let i = 0; i < e.results.length; i++) {
        const piece = e.results[i][0]?.transcript || '';
        if (e.results[i].isFinal) finals += piece + ' ';
        else interim += piece;
      }
      if (finals.trim()) finalTranscript = finals.trim();
      const display = (finalTranscript || interim).trim();
      interimTextRef.current = display;
      if (display) setTranscript(display);
      if (finalTranscript && e.results[e.results.length - 1]?.isFinal) {
        submitOnce(finalTranscript);
      }
    };

    rec.onerror = (e) => {
      const errorMap = {
        'not-allowed': 'Microphone permission denied. Allow mic access in browser settings.',
        'no-speech': 'No speech detected â€” tap orb to try again.',
        'audio-capture': 'Microphone not found or in use by another app.',
        network: 'Browser speech service unreachable. Switch away from Offline mode to use Whisper.',
      };
      setTranscript(errorMap[e.error] || `Voice error (${e.error || 'unknown'}).`);
      setOrbState('idle');
    };

    rec.onend = () => {
      if (!submitted && interimTextRef.current) {
        submitOnce(interimTextRef.current);
      } else {
        setOrbState((prev) => (prev === 'listening' ? 'idle' : prev));
      }
    };

    recognitionRef.current = rec;
    rec.start();
  };

  const stopActiveVoiceCapture = (cancel = false) => {
    if (vadCaptureRef.current) {
      if (cancel) vadCaptureRef.current.cancel();
      else vadCaptureRef.current.stop();
      vadCaptureRef.current = null;
      setAudioLevel(0);
    }
    if (recognitionRef.current) {
      if (cancel) {
        interimTextRef.current = '';
        recognitionRef.current.abort();
      } else {
        recognitionRef.current.stop();
      }
      recognitionRef.current = null;
    }
  };

  const toggleVoice = async () => {
    if (duplexEnabledRef.current) {
      if (orbState === 'speaking') {
        gaplessPlayerRef.current?.stopAll();
        duplexWsRef.current?.sendBargeIn();
        setOrbState('listening');
        setTranscript('Interrupted â€” listening...');
        return;
      }
      stopDuplexSession();
      setTranscript('Live duplex paused â€” tap orb or Live Duplex to resume.');
      return;
    }

    if (orbState === 'speaking') {
      stopSpeaking();
      setOrbState('idle');
      return;
    }

    if (orbState === 'listening') {
      stopActiveVoiceCapture(false);
      return;
    }

    if (orbState === 'transcribing' || orbState === 'processing') {
      return;
    }

    // Offline mode or no MediaRecorder -> use hardened Web Speech API
    if (selectedModel === 'offline' || !navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
      startWebSpeechFallback();
      return;
    }

    setOrbState('listening');
    setTranscript('Listening... speak now');

    try {
      const capture = await startVadVoiceCapture({
        onLevel: (lvl) => setAudioLevel(lvl),
        onSpeechStart: () => setTranscript('Hearing voice...'),
      });
      vadCaptureRef.current = capture;

      const recorded = await capture.result;
      vadCaptureRef.current = null;
      setAudioLevel(0);

      if (recorded.cancelled) {
        setTranscript('Voice input cancelled.');
        setOrbState('idle');
        return;
      }

      if (!recorded.hadSpeech && recorded.durationMs > 5000) {
        setTranscript('No speech detected â€” tap orb to try again.');
        setOrbState('idle');
        return;
      }

      if (!recorded.blob || recorded.blob.size < 900 || recorded.durationMs < 250) {
        setTranscript('Recording too short â€” tap orb and speak clearly.');
        setOrbState('idle');
        return;
      }

      setOrbState('transcribing');
      setTranscript('Transcribing via Whisper...');

      const audioBase64 = await blobToBase64(recorded.blob);
      const ext = recorded.mimeType.includes('mp4') ? 'm4a' : recorded.mimeType.includes('ogg') ? 'ogg' : 'webm';
      const res = await fetch(`${API_BASE}/api/audio/transcribe`, {
        method: 'POST',
        headers: authHeaders({ 'Content-Type': 'application/json' }),
        body: JSON.stringify({
          audio_base64: audioBase64,
          filename: `voice.${ext}`,
          mime_type: recorded.mimeType,
        }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok || !data.success) {
        throw new Error(data.detail || 'Transcription failed');
      }

      const text = (data.text || '').trim();
      if (!text) {
        setTranscript('Could not catch any words â€” please try again.');
        setOrbState('idle');
        return;
      }

      handleCommand(text, 'Voice Input');
    } catch (err) {
      vadCaptureRef.current = null;
      setAudioLevel(0);
      if (err?.name === 'NotAllowedError' || err?.name === 'PermissionDeniedError') {
        setTranscript('Microphone permission denied. Allow mic access in browser settings.');
        setOrbState('idle');
        return;
      }
      // Fallback to Web Speech if Whisper/MediaRecorder failed
      if (window.SpeechRecognition || window.webkitSpeechRecognition) {
        startWebSpeechFallback();
      } else {
        setTranscript(err?.message || 'Voice capture unavailable.');
        setOrbState('idle');
      }
    }
  };

  useEffect(() => {
    const onKeyDown = (e) => {
      if (e.ctrlKey && e.code === 'Space') {
        e.preventDefault();
        toggleVoice();
      } else if (e.key === 'Escape') {
        if (orbState === 'speaking') {
          gaplessPlayerRef.current?.stopAll();
          duplexWsRef.current?.sendBargeIn();
          stopSpeaking();
          setOrbState(duplexEnabledRef.current ? 'listening' : 'idle');
        } else if (duplexEnabledRef.current) {
          stopDuplexSession();
        } else if (orbState === 'listening') {
          stopActiveVoiceCapture(true);
        }
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  });

  const handleAuth = async (mode, username, password) => {
    try {
      const res = await fetch(`${API_BASE}/api/auth/${mode}`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ username, password }),
      });
      const data = await res.json();
      if (!res.ok) return data.detail || 'Authentication failed';
      localStorage.setItem('friday_token', data.token);
      setToken(data.token);
      setUser(data.user);
      return '';
    } catch {
      return 'Server unreachable';
    }
  };

  const handleLogout = () => {
    localStorage.removeItem('friday_token');
    setToken('');
    setUser(null);
  };

  return (
    <div
      data-theme={themeMode}
      style={{
        position: 'relative',
        minHeight: '100vh',
        background:
          themeMode === 'autumn'
            ? 'radial-gradient(ellipse 90% 60% at 20% 10%, rgba(238, 107, 36, 0.18), transparent 55%), radial-gradient(ellipse 70% 50% at 85% 80%, rgba(255, 190, 120, 0.12), transparent 55%), #14060c'
            : 'radial-gradient(ellipse 90% 60% at 20% 10%, rgba(100, 232, 255, 0.12), transparent 55%), radial-gradient(ellipse 70% 50% at 85% 80%, rgba(129, 140, 248, 0.1), transparent 55%), #060911',
        '--cyan': themeMode === 'autumn' ? '#ee6b24' : '#64e8ff',
        color: '#f1f5f9',
        display: 'flex',
        flexDirection: 'column',
        padding: 'clamp(10px, 2vw, 18px) clamp(12px, 3vw, 24px)',
        fontFamily: "'Inter', sans-serif",
      }}
    >
      {/* Portfolio-main Moody Atmospheric Background */}
      <div
        aria-hidden="true"
        style={{
          position: 'fixed',
          top: 0,
          left: 0,
          width: '100%',
          height: '100dvh',
          zIndex: 0,
          pointerEvents: 'none',
          background:
            themeMode === 'autumn'
              ? 'radial-gradient(ellipse 90% 60% at 20% 10%, rgba(238, 107, 36, 0.2), transparent 55%), radial-gradient(ellipse 70% 50% at 85% 80%, rgba(255, 190, 120, 0.14), transparent 55%), #14060c'
              : 'radial-gradient(ellipse 90% 60% at 20% 10%, rgba(100, 232, 255, 0.14), transparent 55%), radial-gradient(ellipse 70% 50% at 85% 80%, rgba(129, 140, 248, 0.1), transparent 55%), #060911',
        }}
      />



      {!isDesktop && (
        <button
          onClick={() => setMobileMenuOpen((o) => !o)}
          className="mono"
          aria-label={mobileMenuOpen ? 'Close menu' : 'Open menu'} aria-expanded={mobileMenuOpen}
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
          {mobileMenuOpen ? 'Close' : 'Menu +'}
        </button>
      )}

      {!isDesktop && mobileMenuOpen && (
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
              { num: '01', label: 'Home', action: () => setView('landing') },
              {
                num: '02',
                label: 'Capabilities',
                action: () => {
                  setView('landing');
                  setTimeout(() => document.getElementById('capabilities')?.scrollIntoView({ behavior: 'smooth' }), 80);
                },
              },
              { num: '03', label: 'Vault', action: () => setDrawerOpen(true) },
              { num: '04', label: 'Voice Cockpit', action: () => launchWithPrompt('') },
              {
                num: '05',
                label: 'Theme: ' + (themeMode === 'autumn' ? 'Autumn' : 'Moody'),
                action: () => setThemeMode((m) => (m === 'moody' ? 'autumn' : 'moody')),
              },
            ].map((item, idx) => (
              <motion.button
                key={item.num}
                initial={{ opacity: 0, y: 18 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: 0.08 + idx * 0.05 }}
                whileHover={{ x: 8, color: 'var(--cyan)' }}
                onClick={() => {
                  item.action();
                  setMobileMenuOpen(false);
                }}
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

      {/* Top Header */}
      <header className="fr-header">
        <div className="fr-brand">
          <div className="fr-logo" onClick={() => setView('landing')}>
            <span style={{ color: 'var(--cyan)' }}>F.R.I.D.A.Y.</span>{' '}
            <small style={{ color: '#f8fafc', fontSize: '0.85rem', fontWeight: 400 }}>v2</small>
          </div>
          <span className="fr-divider" style={{ width: 1, height: 18, background: 'rgba(255,255,255,0.12)' }} />
          <div style={{ display: 'flex', alignItems: 'center', gap: 8, fontSize: '0.85rem', color: '#cbd5e1' }}>
            <span style={{
              width: 8, height: 8, borderRadius: '50%',
              background: backendOnline ? '#4ade80' : '#f87171',
              boxShadow: backendOnline ? '0 0 8px #4ade80' : 'none',
            }} />
            <span className="fr-status-text">{aiEnabled ? 'Multi-Model AI' : 'FRIDAY Core'}</span>
          </div>
        </div>

        <div className="fr-actions" style={{ color: '#94a3b8' }}>
          <button className="fr-mobile-hide" onClick={() => setDrawerOpen(true)}
            title="Notes, Tasks & Memory Vault"
            style={{
              padding: '6px 12px', borderRadius: 8, background: 'rgba(34,211,238,0.1)',
              border: '1px solid rgba(34,211,238,0.28)', color: 'var(--cyan)', cursor: 'pointer',
              display: 'flex', alignItems: 'center', gap: 6, fontSize: '0.78rem',
            }}
          >
            <Layers size={14} /> <span className="fr-vault-label">Vault</span>
          </button>

          {view === 'dashboard' ? (
            <>
              <button
                onClick={() => setVoiceOutput((v) => { if (v) stopSpeaking(); return !v; })}
                title={voiceOutput ? 'Mute voice' : 'Enable voice'}
                style={{ background: 'none', border: 'none', color: voiceOutput ? 'var(--cyan)' : '#64748b', cursor: 'pointer' }}
              >
                {voiceOutput ? <Volume2 size={18} /> : <VolumeX size={18} />}
              </button>
              <button
                className="fr-mobile-hide"
                onClick={() => setView('landing')}
                style={{
                  padding: '6px 12px', borderRadius: 8, background: 'rgba(255,255,255,0.06)',
                  border: '1px solid rgba(255,255,255,0.1)', color: '#f8fafc', cursor: 'pointer',
                  display: 'flex', alignItems: 'center', gap: 5, fontSize: '0.8rem',
                }}
              >
                <ArrowLeft size={14} /> Home
              </button>
            </>
          ) : (
            <>
              <button
                className="fr-theme-btn mono"
                onClick={() => setThemeMode((m) => (m === 'moody' ? 'autumn' : 'moody'))}
                title="Switch theme"
                style={{
                  padding: '7px 12px', borderRadius: 999, border: '1px solid rgba(220,230,237,0.16)',
                  background: 'rgba(255,255,255,0.04)', color: themeMode === 'autumn' ? '#ee6b24' : '#64e8ff',
                  fontSize: '0.75rem', cursor: 'pointer', textTransform: 'uppercase',
                }}
              >
                {themeMode === 'autumn' ? 'Autumn' : 'Moody'}
              </button>
              <button
                className="fr-cta fr-mobile-hide"
                onClick={() => launchWithPrompt('')}
                style={{
                  padding: '8px 14px', borderRadius: 999, border: 'none', background: '#f4f1ea',
                  color: '#0e0e0d', fontWeight: 600, cursor: 'pointer', display: 'flex',
                  alignItems: 'center', gap: 6, fontSize: '0.82rem',
                }}
              >
                Voice Cockpit <ArrowRight size={14} />
              </button>
            </>
          )}
        </div>
      </header>

      <AnimatePresence mode="wait">
        {view === 'landing' ? (
          <LandingPage
            capabilities={HISTORY_CARDS}
            onLaunch={launchWithPrompt}
            accent={themeMode === 'autumn' ? '#ee6b24' : '#64e8ff'}
          />
        ) : (
          <Suspense key="dashboard" fallback={null}>
            <VoiceWorkspace
              historyCards={HISTORY_CARDS}
              orbState={orbState}
              audioLevel={audioLevel}
              audioLevelRef={audioLevelRef}
              transcript={transcript}
              activeResult={activeResult}
              activeTool={activeTool}
              messages={messages}
              preferences={preferences}
              selectedModel={selectedModel}
              duplexEnabled={duplexEnabled}
              duplexConnected={duplexConnected}
              duplexMuted={duplexMuted}
              onSelectModel={setSelectedModel}
              onCommand={handleCommand}
              onRunBriefing={runBriefing}
              onClearMessages={() => {
                setMessages([]);
                setConversationId(null);
              }}
              onToggleVoice={toggleVoice}
              onToggleDuplex={toggleDuplex}
              onToggleMute={toggleDuplexMute}
              onInterrupt={interruptDuplexTurn}
              onGoHome={() => setView('landing')}
            />
          </Suspense>
        )}
      </AnimatePresence>

      <WorkspaceDrawer
        open={drawerOpen}
        onClose={() => setDrawerOpen(false)}
        notes={notes}
        tasks={tasks}
        memories={memories}
        preferences={preferences}
        personaModes={personaModes}
        voiceProfiles={voiceProfiles}
        user={user}
        onTestVoice={(voiceId) =>
          speak(`At your service, ${preferences?.address_as || 'Sir'}. All primary systems are online.`, voiceId)
        }
        onSavePreferences={async (updates) => {
          const res = await fetch(`${API_BASE}/api/preferences`, {
            method: 'PATCH',
            headers: authHeaders({ 'Content-Type': 'application/json' }),
            body: JSON.stringify(updates),
          });
          if (res.ok) {
            const d = await res.json();
            if (d.preferences) setPreferences(d.preferences);
          }
        }}
        onToggleTask={async (id, completed) => {
          await fetch(`${API_BASE}/api/tasks/${id}`, {
            method: 'PATCH',
            headers: authHeaders({ 'Content-Type': 'application/json' }),
            body: JSON.stringify({ completed }),
          });
          syncWorkspaceData();
        }}
        onDeleteTask={async (id) => {
          await fetch(`${API_BASE}/api/tasks/${id}`, { method: 'DELETE', headers: authHeaders() });
          syncWorkspaceData();
        }}
        onDeleteNote={async (id) => {
          await fetch(`${API_BASE}/api/notes/${id}`, { method: 'DELETE', headers: authHeaders() });
          syncWorkspaceData();
        }}
        onDeleteMemory={async (id) => {
          await fetch(`${API_BASE}/api/memories/${id}`, { method: 'DELETE', headers: authHeaders() });
          syncWorkspaceData();
        }}
        onAuth={handleAuth}
        onLogout={handleLogout}
      />
    </div >
  );
}
