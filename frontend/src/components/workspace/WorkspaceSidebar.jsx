import { Activity, Radio } from 'lucide-react';
import VoiceOrb from '../VoiceOrb';

export default function WorkspaceSidebar({
  orbState,
  audioLevel,
  audioLevelRef,
  onToggleVoice,
  onToggleDuplex,
  onRunBriefing,
  onCommand,
  historyCards,
  statusHeadline,
  transcript,
}) {
  return (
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
  );
}
