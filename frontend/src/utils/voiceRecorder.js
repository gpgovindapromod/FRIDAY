/** Unified single-stream microphone recorder with real-time RMS metering & silence VAD. */

function pickSupportedMimeType() {
  if (typeof MediaRecorder === 'undefined') return '';
  const candidates = [
    'audio/webm;codecs=opus',
    'audio/webm',
    'audio/ogg;codecs=opus',
    'audio/mp4',
  ];
  return candidates.find((m) => MediaRecorder.isTypeSupported(m)) || '';
}

export function blobToBase64(blob) {
  return new Promise((resolve, reject) => {
    const reader = new FileReader();
    reader.onloadend = () => {
      const result = String(reader.result || '');
      const idx = result.indexOf(',');
      if (idx === -1) reject(new Error('Invalid audio encoding'));
      else resolve(result.slice(idx + 1));
    };
    reader.onerror = () => reject(new Error('Failed to read recorded audio'));
    reader.readAsDataURL(blob);
  });
}

/**
 * Start recording from a single MediaStream, emit normalized RMS (0..1),
 * and resolve with { blob, mimeType, hadSpeech, cancelled } on silence or manual stop.
 */
export async function startVadVoiceCapture({
  onLevel,
  onSpeechStart,
  speechThreshold = 0.035,
  silenceMs = 1350,
  noSpeechTimeoutMs = 6000,
  maxDurationMs = 15000,
} = {}) {
  if (!navigator.mediaDevices?.getUserMedia || typeof MediaRecorder === 'undefined') {
    throw new Error('Microphone recording is not supported in this browser.');
  }

  const stream = await navigator.mediaDevices.getUserMedia({
    audio: {
      echoCancellation: true,
      noiseSuppression: true,
      autoGainControl: true,
    },
  });

  const mimeType = pickSupportedMimeType();
  const recorder = mimeType ? new MediaRecorder(stream, { mimeType }) : new MediaRecorder(stream);
  const chunks = [];

  const AudioCtx = window.AudioContext || window.webkitAudioContext;
  const audioCtx = AudioCtx ? new AudioCtx() : null;
  let rafId = null;
  let finished = false;
  let cancelled = false;
  let hadSpeech = false;
  let speechStartedAt = 0;
  let lastSoundAt = performance.now();
  const startedAt = performance.now();

  const cleanup = () => {
    if (rafId) cancelAnimationFrame(rafId);
    rafId = null;
    stream.getTracks().forEach((t) => t.stop());
    if (audioCtx) audioCtx.close().catch(() => {});
    onLevel?.(0);
  };

  let resolveResult;
  const resultPromise = new Promise((resolve) => {
    resolveResult = resolve;
  });

  recorder.ondataavailable = (ev) => {
    if (ev.data && ev.data.size > 0) chunks.push(ev.data);
  };

  recorder.onstop = () => {
    cleanup();
    const outMime = recorder.mimeType || mimeType || 'audio/webm';
    const blob = new Blob(chunks, { type: outMime });
    resolveResult({
      blob,
      mimeType: outMime.split(';')[0],
      hadSpeech,
      cancelled,
      durationMs: performance.now() - startedAt,
    });
  };

  recorder.onerror = () => {
    if (!finished) {
      finished = true;
      cancelled = true;
      try {
        if (recorder.state !== 'inactive') recorder.stop();
      } catch {
        cleanup();
        resolveResult({ blob: new Blob(), mimeType: 'audio/webm', hadSpeech: false, cancelled: true, durationMs: 0 });
      }
    }
  };

  const stopRecording = (isCancel = false) => {
    if (finished) return;
    finished = true;
    cancelled = isCancel;
    if (recorder.state !== 'inactive') {
      recorder.stop();
    } else {
      cleanup();
      resolveResult({ blob: new Blob(), mimeType: 'audio/webm', hadSpeech: false, cancelled: true, durationMs: 0 });
    }
  };

  if (audioCtx) {
    if (audioCtx.state === 'suspended') audioCtx.resume().catch(() => {});
    const src = audioCtx.createMediaStreamSource(stream);
    const analyser = audioCtx.createAnalyser();
    analyser.fftSize = 512;
    src.connect(analyser);
    const timeBuf = new Uint8Array(analyser.fftSize);

    const tick = () => {
      if (finished) return;
      analyser.getByteTimeDomainData(timeBuf);
      let sumSq = 0;
      for (let i = 0; i < timeBuf.length; i++) {
        const norm = (timeBuf[i] - 128) / 128;
        sumSq += norm * norm;
      }
      const rms = Math.sqrt(sumSq / timeBuf.length);
      onLevel?.(Math.min(rms * 6.5, 1));

      const now = performance.now();
      if (rms >= speechThreshold) {
        if (!hadSpeech) {
          hadSpeech = true;
          speechStartedAt = now;
          onSpeechStart?.();
        }
        lastSoundAt = now;
      } else if (hadSpeech && now - speechStartedAt > 350 && now - lastSoundAt >= silenceMs) {
        stopRecording(false);
        return;
      } else if (!hadSpeech && now - startedAt >= noSpeechTimeoutMs) {
        stopRecording(false);
        return;
      }

      if (now - startedAt >= maxDurationMs) {
        stopRecording(false);
        return;
      }
      rafId = requestAnimationFrame(tick);
    };
    tick();
  }

  recorder.start(200);

  return {
    stop: () => stopRecording(false),
    cancel: () => stopRecording(true),
    result: resultPromise,
  };
}
