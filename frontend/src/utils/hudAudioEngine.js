/** Transparent studio mastering chain for F.R.I.D.A.Y. voice playback (no artificial comb/beep artifacts). */

let sharedCtx = null;

function getAudioContext() {
  if (typeof window === 'undefined') return null;
  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  if (!AudioCtx) return null;
  if (!sharedCtx) {
    sharedCtx = new AudioCtx();
  }
  if (sharedCtx.state === 'suspended') {
    sharedCtx.resume().catch(() => {});
  }
  return sharedCtx;
}

/**
 * Attach clean broadcast voice mastering (gentle warmth + clarity + steady leveling)
 * without comb-filter echoes or synthetic beeps.
 */
export function attachHudAudioChain(audioEl) {
  try {
    const ctx = getAudioContext();
    if (!ctx || !audioEl) return null;

    const source = ctx.createMediaElementSource(audioEl);

    const lowShelf = ctx.createBiquadFilter();
    lowShelf.type = 'lowshelf';
    lowShelf.frequency.value = 160;
    lowShelf.gain.value = 1.5;

    const presence = ctx.createBiquadFilter();
    presence.type = 'peaking';
    presence.frequency.value = 3000;
    presence.Q.value = 0.9;
    presence.gain.value = 1.5;

    const compressor = ctx.createDynamicsCompressor();
    compressor.threshold.value = -16;
    compressor.knee.value = 14;
    compressor.ratio.value = 2.8;
    compressor.attack.value = 0.008;
    compressor.release.value = 0.16;

    source.connect(lowShelf);
    lowShelf.connect(presence);
    presence.connect(compressor);
    compressor.connect(ctx.destination);

    return () => {
      try {
        source.disconnect();
        lowShelf.disconnect();
        presence.disconnect();
        compressor.disconnect();
      } catch {
        // Ignore teardown errors
      }
    };
  } catch {
    return null;
  }
}
