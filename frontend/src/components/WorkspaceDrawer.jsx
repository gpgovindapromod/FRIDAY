import { useState, useEffect } from 'react';
import { motion, AnimatePresence } from 'framer-motion';
import { X, CheckCircle2, Circle, Trash2, Brain, StickyNote, CheckSquare, LogIn, LogOut, Sliders } from 'lucide-react';

export default function WorkspaceDrawer({
  open,
  onClose,
  notes,
  tasks,
  memories,
  preferences,
  personaModes,
  voiceProfiles,
  user,
  onToggleTask,
  onDeleteTask,
  onDeleteNote,
  onDeleteMemory,
  onSavePreferences,
  onTestVoice,
  onAuth,
  onLogout,
}) {
  const [tab, setTab] = useState('tasks');
  const [authMode, setAuthMode] = useState('login');
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [authError, setAuthError] = useState('');

  const [addressAs, setAddressAs] = useState(preferences?.address_as || 'Sir');
  const [personaMode, setPersonaMode] = useState(preferences?.persona_mode || 'friday_classic');
  const [homeCity, setHomeCity] = useState(preferences?.home_city || '');
  const [voiceName, setVoiceName] = useState(preferences?.voice_name || 'Charon');
  const [voiceRate, setVoiceRate] = useState(preferences?.voice_rate ?? 1.0);
  const [voicePitch, setVoicePitch] = useState(preferences?.voice_pitch ?? 0.94);
  const [prefSaved, setPrefSaved] = useState(false);

  useEffect(() => {
    if (preferences) {
      setAddressAs(preferences.address_as || 'Sir');
      setPersonaMode(preferences.persona_mode || 'friday_classic');
      setHomeCity(preferences.home_city || '');
      setVoiceName(preferences.voice_name || 'Charon');
      setVoiceRate(preferences.voice_rate ?? 1.0);
      setVoicePitch(preferences.voice_pitch ?? 0.94);
    }
  }, [preferences]);

  const handleAuthSubmit = async (e) => {
    e.preventDefault();
    setAuthError('');
    const err = await onAuth(authMode, username, password);
    if (err) setAuthError(err);
    else {
      setUsername('');
      setPassword('');
    }
  };

  const handlePrefSubmit = async (e) => {
    e.preventDefault();
    await onSavePreferences({
      address_as: addressAs.trim() || 'Sir',
      persona_mode: personaMode,
      home_city: homeCity.trim(),
      voice_name: voiceName,
      voice_rate: Number(voiceRate),
      voice_pitch: Number(voicePitch),
    });
    setPrefSaved(true);
    setTimeout(() => setPrefSaved(false), 2000);
  };

  return (
    <AnimatePresence>
      {open && (
        <motion.div
          initial={{ opacity: 0 }}
          animate={{ opacity: 1 }}
          exit={{ opacity: 0 }}
          onClick={onClose}
          style={{
            position: 'fixed',
            inset: 0,
            background: 'rgba(5, 6, 14, 0.72)',
            backdropFilter: 'blur(6px)',
            zIndex: 50,
            display: 'flex',
            justifyContent: 'flex-end',
          }}
        >
          <motion.aside
            initial={{ x: 380 }}
            animate={{ x: 0 }}
            exit={{ x: 380 }}
            transition={{ type: 'spring', damping: 28, stiffness: 280 }}
            onClick={(e) => e.stopPropagation()}
            style={{
              width: 'min(440px, 100vw)',
              height: '100%',
              background: '#111324',
              borderLeft: '1px solid rgba(255,255,255,0.1)',
              padding: '22px',
              display: 'flex',
              flexDirection: 'column',
              gap: '16px',
            }}
          >
            <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center' }}>
              <span className="mono" style={{ fontSize: '0.8rem', color: '#22d3ee', letterSpacing: '0.1em' }}>
                F.R.I.D.A.Y. VAULT
              </span>
              <button
                onClick={onClose}
                style={{ background: 'none', border: 'none', color: '#94a3b8', cursor: 'pointer' }}
              >
                <X size={18} />
              </button>
            </div>

            {/* Tabs */}
            <div style={{ display: 'flex', gap: '6px', flexWrap: 'wrap' }}>
              {[
                { id: 'tasks', label: 'Tasks', icon: CheckSquare, count: tasks.length },
                { id: 'notes', label: 'Notes', icon: StickyNote, count: notes.length },
                { id: 'memory', label: 'Memory', icon: Brain, count: memories.length },
                { id: 'persona', label: 'Persona', icon: Sliders },
                { id: 'account', label: 'Sync', icon: LogIn },
              ].map((t) => {
                const Icon = t.icon;
                const active = tab === t.id;
                return (
                  <button
                    key={t.id}
                    onClick={() => setTab(t.id)}
                    style={{
                      flex: '1 1 auto',
                      padding: '7px 8px',
                      borderRadius: '10px',
                      background: active ? 'rgba(34, 211, 238, 0.14)' : 'rgba(255,255,255,0.04)',
                      border: `1px solid ${active ? 'rgba(34, 211, 238, 0.45)' : 'rgba(255,255,255,0.08)'}`,
                      color: active ? '#22d3ee' : '#94a3b8',
                      fontSize: '0.73rem',
                      cursor: 'pointer',
                      display: 'flex',
                      alignItems: 'center',
                      justifyContent: 'center',
                      gap: '5px',
                    }}
                  >
                    <Icon size={12} />
                    <span>{t.label}</span>
                    {typeof t.count === 'number' && <span className="mono">({t.count})</span>}
                  </button>
                );
              })}
            </div>

            {/* Content */}
            <div style={{ flex: 1, overflowY: 'auto', display: 'flex', flexDirection: 'column', gap: '10px' }}>
              {tab === 'tasks' &&
                (tasks.length === 0 ? (
                  <p style={{ color: '#64748b', fontSize: '0.88rem' }}>
                    Objective queue clear. Try: &ldquo;Add task calibrate diagnostics&rdquo;.
                  </p>
                ) : (
                  tasks.map((t) => (
                    <div
                      key={t.id}
                      style={{
                        padding: '12px',
                        borderRadius: '12px',
                        background: 'rgba(255,255,255,0.04)',
                        border: '1px solid rgba(255,255,255,0.08)',
                        display: 'flex',
                        alignItems: 'center',
                        gap: '10px',
                      }}
                    >
                      <button
                        onClick={() => onToggleTask(t.id, !t.completed)}
                        style={{ background: 'none', border: 'none', color: t.completed ? '#4ade80' : '#64748b', cursor: 'pointer' }}
                      >
                        {t.completed ? <CheckCircle2 size={18} /> : <Circle size={18} />}
                      </button>
                      <span
                        style={{
                          flex: 1,
                          fontSize: '0.88rem',
                          textDecoration: t.completed ? 'line-through' : 'none',
                          color: t.completed ? '#64748b' : '#f1f5f9',
                        }}
                      >
                        {t.task}
                      </span>
                      <button
                        onClick={() => onDeleteTask(t.id)}
                        style={{ background: 'none', border: 'none', color: '#64748b', cursor: 'pointer' }}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  ))
                ))}

              {tab === 'notes' &&
                (notes.length === 0 ? (
                  <p style={{ color: '#64748b', fontSize: '0.88rem' }}>
                    No notes recorded. Try: &ldquo;Save note architecture review&rdquo;.
                  </p>
                ) : (
                  notes.map((n) => (
                    <div
                      key={n.id}
                      style={{
                        padding: '12px',
                        borderRadius: '12px',
                        background: 'rgba(255,255,255,0.04)',
                        border: '1px solid rgba(255,255,255,0.08)',
                      }}
                    >
                      <div style={{ display: 'flex', justifyContent: 'space-between', marginBottom: '4px' }}>
                        <strong style={{ fontSize: '0.86rem', color: '#22d3ee' }}>{n.title}</strong>
                        <button
                          onClick={() => onDeleteNote(n.id)}
                          style={{ background: 'none', border: 'none', color: '#64748b', cursor: 'pointer' }}
                        >
                          <Trash2 size={14} />
                        </button>
                      </div>
                      <p style={{ fontSize: '0.84rem', color: '#cbd5e1', whiteSpace: 'pre-wrap' }}>{n.content}</p>
                    </div>
                  ))
                ))}

              {tab === 'memory' &&
                (memories.length === 0 ? (
                  <p style={{ color: '#64748b', fontSize: '0.88rem' }}>
                    Long-term semantic memories appear here as F.R.I.D.A.Y. learns your preferences.
                  </p>
                ) : (
                  memories.map((m) => (
                    <div
                      key={m.id}
                      style={{
                        padding: '12px',
                        borderRadius: '12px',
                        background: 'rgba(168, 85, 247, 0.08)',
                        border: '1px solid rgba(168, 85, 247, 0.22)',
                        display: 'flex',
                        justifyContent: 'space-between',
                        gap: '8px',
                      }}
                    >
                      <div>
                        <span className="mono" style={{ fontSize: '0.68rem', color: '#c084fc', textTransform: 'uppercase' }}>
                          {m.category}
                        </span>
                        <p style={{ fontSize: '0.85rem', color: '#f1f5f9', marginTop: '3px' }}>{m.fact}</p>
                      </div>
                      <button
                        onClick={() => onDeleteMemory(m.id)}
                        style={{ background: 'none', border: 'none', color: '#64748b', cursor: 'pointer' }}
                      >
                        <Trash2 size={14} />
                      </button>
                    </div>
                  ))
                ))}

              {tab === 'persona' && (
                <form onSubmit={handlePrefSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  <div>
                    <label className="mono" style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '6px' }}>
                      HOW F.R.I.D.A.Y. ADDRESSES YOU
                    </label>
                    <input
                      type="text"
                      value={addressAs}
                      onChange={(e) => setAddressAs(e.target.value)}
                      placeholder="Sir / Boss / Your name"
                      style={{
                        width: '100%',
                        padding: '10px 12px',
                        borderRadius: '10px',
                        background: 'rgba(255,255,255,0.05)',
                        border: '1px solid rgba(255,255,255,0.12)',
                        color: '#f8fafc',
                      }}
                    />
                  </div>

                  <div>
                    <label className="mono" style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '6px' }}>
                      CHARACTER MODE
                    </label>
                    <div style={{ display: 'flex', flexDirection: 'column', gap: '8px' }}>
                      {(personaModes?.length
                        ? personaModes
                        : [
                            { id: 'friday_classic', label: 'F.R.I.D.A.Y. Classic', description: 'Poised British chief-of-staff with dry wit.' },
                            { id: 'tactical_brief', label: 'Tactical Brief', description: 'Ultra-concise high-signal telemetry.' },
                            { id: 'deep_architect', label: 'Deep Architect', description: 'Rigorous systems & engineering depth.' },
                            { id: 'witty_banter', label: 'Workshop Wit', description: 'Sharper Stark-workshop deadpan banter.' },
                          ]
                      ).map((m) => (
                        <button
                          key={m.id}
                          type="button"
                          onClick={() => setPersonaMode(m.id)}
                          style={{
                            textAlign: 'left',
                            padding: '10px 12px',
                            borderRadius: '10px',
                            background: personaMode === m.id ? 'rgba(34,211,238,0.12)' : 'rgba(255,255,255,0.03)',
                            border: `1px solid ${personaMode === m.id ? 'rgba(34,211,238,0.45)' : 'rgba(255,255,255,0.08)'}`,
                            color: '#f1f5f9',
                            cursor: 'pointer',
                          }}
                        >
                          <div style={{ fontSize: '0.85rem', fontWeight: 600, color: personaMode === m.id ? '#22d3ee' : '#f8fafc' }}>
                            {m.label}
                          </div>
                          <div style={{ fontSize: '0.76rem', color: '#94a3b8', marginTop: '2px' }}>{m.description}</div>
                        </button>
                      ))}
                    </div>
                  </div>

                  <div>
                    <div style={{ display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: '6px' }}>
                      <label className="mono" style={{ fontSize: '0.72rem', color: '#94a3b8' }}>
                        NEURAL VOICE PROFILE
                      </label>
                      <button
                        type="button"
                        onClick={() => onTestVoice?.(voiceName)}
                        style={{
                          padding: '3px 8px',
                          borderRadius: '6px',
                          background: 'rgba(34,211,238,0.12)',
                          border: '1px solid rgba(34,211,238,0.35)',
                          color: '#22d3ee',
                          fontSize: '0.7rem',
                          cursor: 'pointer',
                        }}
                      >
                        Test Voice
                      </button>
                    </div>
                    <select
                      value={voiceName}
                      onChange={(e) => setVoiceName(e.target.value)}
                      style={{
                        width: '100%',
                        padding: '10px 12px',
                        borderRadius: '10px',
                        background: 'rgba(15,18,34,0.95)',
                        border: '1px solid rgba(255,255,255,0.12)',
                        color: '#f8fafc',
                      }}
                    >
                      {(voiceProfiles?.length
                        ? voiceProfiles
                        : [
                            { id: 'Charon', description: 'F.R.I.D.A.Y. Classic (British)' },
                            { id: 'Orus', description: 'Executive Firm' },
                            { id: 'Iapetus', description: 'Calm Analytical' },
                            { id: 'Fenrir', description: 'Deep Resonant' },
                            { id: 'Ryan', description: 'British Fast' },
                          ]
                      ).map((v) => (
                        <option key={v.id} value={v.id} style={{ background: '#111324' }}>
                          {v.id} — {v.description}
                        </option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="mono" style={{ fontSize: '0.72rem', color: '#94a3b8', display: 'block', marginBottom: '6px' }}>
                      HOME CITY (FOR BRIEFINGS)
                    </label>
                    <input
                      type="text"
                      value={homeCity}
                      onChange={(e) => setHomeCity(e.target.value)}
                      placeholder="e.g. London, Bengaluru, New York"
                      style={{
                        width: '100%',
                        padding: '10px 12px',
                        borderRadius: '10px',
                        background: 'rgba(255,255,255,0.05)',
                        border: '1px solid rgba(255,255,255,0.12)',
                        color: '#f8fafc',
                      }}
                    />
                  </div>

                  <div style={{ display: 'grid', gridTemplateColumns: '1fr 1fr', gap: '10px' }}>
                    <div>
                      <label className="mono" style={{ fontSize: '0.7rem', color: '#94a3b8' }}>
                        VOICE PACE ({Number(voiceRate).toFixed(2)}x)
                      </label>
                      <input
                        type="range"
                        min="0.75"
                        max="1.35"
                        step="0.02"
                        value={voiceRate}
                        onChange={(e) => setVoiceRate(e.target.value)}
                        style={{ width: '100%' }}
                      />
                    </div>
                    <div>
                      <label className="mono" style={{ fontSize: '0.7rem', color: '#94a3b8' }}>
                        VOICE PITCH ({Number(voicePitch).toFixed(2)})
                      </label>
                      <input
                        type="range"
                        min="0.75"
                        max="1.15"
                        step="0.02"
                        value={voicePitch}
                        onChange={(e) => setVoicePitch(e.target.value)}
                        style={{ width: '100%' }}
                      />
                    </div>
                  </div>

                  <button
                    type="submit"
                    style={{
                      padding: '10px',
                      borderRadius: '10px',
                      border: 'none',
                      background: '#22d3ee',
                      color: '#0c0d1a',
                      fontWeight: 600,
                      cursor: 'pointer',
                    }}
                  >
                    {prefSaved ? 'Configuration Saved' : 'Save Character Settings'}
                  </button>
                </form>
              )}

              {tab === 'account' && (
                <div style={{ display: 'flex', flexDirection: 'column', gap: '12px' }}>
                  {user && user.id !== 'guest' ? (
                    <div style={{ padding: '14px', borderRadius: '12px', background: 'rgba(34,211,238,0.08)', border: '1px solid rgba(34,211,238,0.25)' }}>
                      <p style={{ fontSize: '0.9rem', marginBottom: '10px' }}>
                        Signed in as <strong>{user.display_name || user.username}</strong> — synced across Web &amp; Android.
                      </p>
                      <button
                        onClick={onLogout}
                        style={{
                          padding: '8px 14px',
                          borderRadius: '10px',
                          border: '1px solid rgba(255,255,255,0.15)',
                          background: 'rgba(255,255,255,0.06)',
                          color: '#f8fafc',
                          cursor: 'pointer',
                          display: 'inline-flex',
                          alignItems: 'center',
                          gap: '6px',
                        }}
                      >
                        <LogOut size={14} /> Sign Out
                      </button>
                    </div>
                  ) : (
                    <form onSubmit={handleAuthSubmit} style={{ display: 'flex', flexDirection: 'column', gap: '10px' }}>
                      <p style={{ fontSize: '0.84rem', color: '#94a3b8' }}>
                        Sign in to sync conversations, persona, notes, tasks, and memories across Web and Android.
                      </p>
                      <input
                        type="text"
                        placeholder="Username"
                        value={username}
                        onChange={(e) => setUsername(e.target.value)}
                        required
                        style={{
                          padding: '10px 12px',
                          borderRadius: '10px',
                          background: 'rgba(255,255,255,0.05)',
                          border: '1px solid rgba(255,255,255,0.12)',
                          color: '#f8fafc',
                        }}
                      />
                      <input
                        type="password"
                        placeholder="Password"
                        value={password}
                        onChange={(e) => setPassword(e.target.value)}
                        required
                        style={{
                          padding: '10px 12px',
                          borderRadius: '10px',
                          background: 'rgba(255,255,255,0.05)',
                          border: '1px solid rgba(255,255,255,0.12)',
                          color: '#f8fafc',
                        }}
                      />
                      {authError && <p style={{ color: '#f87171', fontSize: '0.8rem' }}>{authError}</p>}
                      <button
                        type="submit"
                        style={{
                          padding: '10px',
                          borderRadius: '10px',
                          border: 'none',
                          background: '#22d3ee',
                          color: '#0c0d1a',
                          fontWeight: 600,
                          cursor: 'pointer',
                        }}
                      >
                        {authMode === 'login' ? 'Sign In' : 'Create Account'}
                      </button>
                      <button
                        type="button"
                        onClick={() => setAuthMode((m) => (m === 'login' ? 'register' : 'login'))}
                        style={{ background: 'none', border: 'none', color: '#22d3ee', fontSize: '0.8rem', cursor: 'pointer' }}
                      >
                        {authMode === 'login' ? 'Need an account? Register' : 'Already have an account? Sign in'}
                      </button>
                    </form>
                  )}
                </div>
              )}
            </div>
          </motion.aside>
        </motion.div>
      )}
    </AnimatePresence>
  );
}
