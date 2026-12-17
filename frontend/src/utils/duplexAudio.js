const TARGET_SAMPLE_RATE = 16000;

function base64ToArrayBuffer(b64) {
  const binary = window.atob(b64);
  const len = binary.length;
  const bytes = new Uint8Array(len);
  for (let i = 0; i < len; i += 1) {
    bytes[i] = binary.charCodeAt(i);
  }
  return bytes.buffer;
}

export function uint8ToBase64(bytes) {
  let binary = "";
  const chunkSize = 0x8000;
  for (let i = 0; i < bytes.length; i += chunkSize) {
    const slice = bytes.subarray(i, i + chunkSize);
    binary += String.fromCharCode.apply(null, slice);
  }
  return window.btoa(binary);
}

/**
 * Downsample a single contiguous Float32Array to 16kHz using boxcar anti-aliased averaging.
 * Avoiding per-chunk resampling prevents boundary phase-slip and zipper distortion.
 */
function downsampleContiguousTo16k(input, sourceRate) {
  if (!sourceRate || sourceRate === TARGET_SAMPLE_RATE) {
    return input;
  }
  const ratio = sourceRate / TARGET_SAMPLE_RATE;
  const outLength = Math.max(1, Math.floor(input.length / ratio));
  const out = new Float32Array(outLength);
  for (let i = 0; i < outLength; i += 1) {
    const start = Math.floor(i * ratio);
    const end = Math.min(input.length, Math.max(start + 1, Math.ceil((i + 1) * ratio)));
    let sum = 0;
    for (let j = start; j < end; j += 1) {
      sum += input[j];
    }
    out[i] = sum / (end - start);
  }
  return out;
}

/**
 * Encode Float32 mono PCM samples into a 16-bit PCM WAV Uint8Array.
 */
export function encodePcm16Wav(samples, sampleRate = TARGET_SAMPLE_RATE) {
  const dataLength = samples.length * 2;
  const buffer = new ArrayBuffer(44 + dataLength);
  const view = new DataView(buffer);

  const writeStr = (offset, str) => {
    for (let i = 0; i < str.length; i += 1) {
      view.setUint8(offset + i, str.charCodeAt(i));
    }
  };

  writeStr(0, "RIFF");
  view.setUint32(4, 36 + dataLength, true);
  writeStr(8, "WAVE");
  writeStr(12, "fmt ");
  view.setUint32(16, 16, true);
  view.setUint16(20, 1, true);
  view.setUint16(22, 1, true);
  view.setUint32(24, sampleRate, true);
  view.setUint32(28, sampleRate * 2, true);
  view.setUint16(32, 2, true);
  view.setUint16(34, 16, true);
  writeStr(36, "data");
  view.setUint32(40, dataLength, true);

  let offset = 44;
  for (let i = 0; i < samples.length; i += 1) {
    const clamped = Math.max(-1, Math.min(1, samples[i]));
    view.setInt16(offset, clamped < 0 ? clamped * 0x8000 : clamped * 0x7fff, true);
    offset += 2;
  }
  return new Uint8Array(buffer);
}

/**
 * Sample-accurate Web Audio gapless player with instant <1ms barge-in stop.
 */
export class GaplessAudioPlayer {
  constructor({ onSpeakingChange, onPlaybackLevel } = {}) {
    this.onSpeakingChange = onSpeakingChange;
    this.onPlaybackLevel = onPlaybackLevel;
    this.ctx = null;
    this.masterGain = null;
    this.analyser = null;
    this.nextStartTime = 0;
    this.activeSources = new Set();
    this.decodeChain = Promise.resolve();
    this.epoch = 0;
    this.activeTurnId = null;
    this.isSpeaking = false;
    this.playbackRate = 1.0;
    this._levelTimer = null;
  }

  _ensureGraph() {
    if (this.ctx) {
      return this.ctx;
    }
    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    const ctx = new AudioCtx();

    const lowShelf = ctx.createBiquadFilter();
    lowShelf.type = "lowshelf";
    lowShelf.frequency.value = 160;
    lowShelf.gain.value = 1.5;

    const presence = ctx.createBiquadFilter();
    presence.type = "peaking";
    presence.frequency.value = 3000;
    presence.Q.value = 0.8;
    presence.gain.value = 1.5;

    const compressor = ctx.createDynamicsCompressor();
    compressor.threshold.value = -16;
    compressor.knee.value = 12;
    compressor.ratio.value = 2.8;
    compressor.attack.value = 0.004;
    compressor.release.value = 0.14;

    const masterGain = ctx.createGain();
    masterGain.gain.value = 1.0;

    const analyser = ctx.createAnalyser();
    analyser.fftSize = 256;

    masterGain.connect(lowShelf);
    lowShelf.connect(presence);
    presence.connect(compressor);
    compressor.connect(analyser);
    analyser.connect(ctx.destination);

    this.ctx = ctx;
    this.masterGain = masterGain;
    this.analyser = analyser;
    return ctx;
  }

  async unlock() {
    const ctx = this._ensureGraph();
    if (ctx.state === "suspended") {
      try {
        await ctx.resume();
      } catch {
        // Ignore resume failure prior to gesture
      }
    }
  }

  setRate(rate) {
    this.playbackRate = Math.max(0.7, Math.min(1.5, Number(rate) || 1.0));
  }

  _setSpeaking(speaking) {
    if (this.isSpeaking === speaking) {
      return;
    }
    this.isSpeaking = speaking;
    this.onSpeakingChange?.(speaking);
    if (speaking && this.analyser && !this._levelTimer) {
      const bins = new Uint8Array(this.analyser.frequencyBinCount);
      this._levelTimer = window.setInterval(() => {
        if (!this.analyser || !this.isSpeaking) {
          return;
        }
        this.analyser.getByteTimeDomainData(bins);
        let sum = 0;
        for (let i = 0; i < bins.length; i += 1) {
          const norm = (bins[i] - 128) / 128;
          sum += norm * norm;
        }
        const rms = Math.sqrt(sum / bins.length);
        this.onPlaybackLevel?.(Math.min(1, rms * 3.5));
      }, 45);
    } else if (!speaking && this._levelTimer) {
      window.clearInterval(this._levelTimer);
      this._levelTimer = null;
      this.onPlaybackLevel?.(0);
    }
  }

  enqueueBase64(b64Audio, turnId = null) {
    if (!b64Audio) {
      return;
    }
    const ctx = this._ensureGraph();
    if (ctx.state === "suspended") {
      ctx.resume().catch(() => {});
    }

    if (turnId && this.activeTurnId && turnId !== this.activeTurnId) {
      this.stopAll();
    }
    if (turnId) {
      this.activeTurnId = turnId;
    }

    const enqueueEpoch = this.epoch;
    this.decodeChain = this.decodeChain
      .then(async () => {
        if (enqueueEpoch !== this.epoch) {
          return;
        }
        const rawBuf = base64ToArrayBuffer(b64Audio);
        const decoded = await ctx.decodeAudioData(rawBuf);
        if (enqueueEpoch !== this.epoch) {
          return;
        }

        const source = ctx.createBufferSource();
        source.buffer = decoded;
        source.playbackRate.value = this.playbackRate;
        source.connect(this.masterGain);

        const now = ctx.currentTime;
        const startAt = Math.max(now + 0.005, this.nextStartTime);
        const duration = decoded.duration / this.playbackRate;
        this.nextStartTime = startAt + duration;

        this.activeSources.add(source);
        this._setSpeaking(true);

        source.onended = () => {
          this.activeSources.delete(source);
          if (this.activeSources.size === 0 && enqueueEpoch === this.epoch) {
            this.nextStartTime = 0;
            this._setSpeaking(false);
          }
        };
        source.start(startAt);
      })
      .catch(() => {
        if (this.activeSources.size === 0) {
          this._setSpeaking(false);
        }
      });
  }

  stopAll(nextTurnId = null) {
    this.epoch += 1;
    this.activeTurnId = nextTurnId;
    this.nextStartTime = 0;
    for (const src of this.activeSources) {
      try {
        src.onended = null;
        src.stop(0);
        src.disconnect();
      } catch {
        // Ignore already-stopped source
      }
    }
    this.activeSources.clear();
    this._setSpeaking(false);
  }

  close() {
    this.stopAll();
    if (this.ctx && this.ctx.state !== "closed") {
      this.ctx.close().catch(() => {});
    }
    this.ctx = null;
  }
}

/**
 * Persistent full-duplex microphone session capturing clean native-rate PCM with
 * multi-frame onset confirmation, speaker echo-tail blanking, and sustained barge-in detection.
 */
export class DuplexMicSession {
  constructor({
    onLevel,
    onSpeechStart,
    onUtterance,
    onBargeIn,
    onError,
  } = {}) {
    this.onLevel = onLevel;
    this.onSpeechStart = onSpeechStart;
    this.onUtterance = onUtterance;
    this.onBargeIn = onBargeIn;
    this.onError = onError;

    this.stream = null;
    this.ctx = null;
    this.sourceRate = 48000;
    this.processor = null;
    this.source = null;
    this.muteGain = null;
    this.isAssistantSpeaking = false;
    this.paused = false;
    this.closed = false;

    this.warmupUntil = 0;
    this.echoCooldownUntil = 0;
    this.preRollChunks = [];
    this.preRollSamples = 0;
    this.maxPreRollSamples = 18000;

    this.onsetChunks = [];
    this.onsetCount = 0;
    this.bargeFrames = 0;

    this.speechChunks = [];
    this.speechSamples = 0;
    this.inSpeech = false;
    this.speechStartedAt = 0;
    this.lastVoiceAt = 0;
    this.voicedFrames = 0;
    this.peakRms = 0;
    this.noiseFloor = 0.008;
  }

  setAssistantSpeaking(speaking) {
    const next = Boolean(speaking);
    if (this.isAssistantSpeaking && !next) {
      // Blank room reverb / hardware tail right after F.R.I.D.A.Y. stops talking
      this.echoCooldownUntil = performance.now() + 300;
      this.preRollChunks = [];
      this.preRollSamples = 0;
    } else if (next) {
      this.preRollChunks = [];
      this.preRollSamples = 0;
      this.onsetChunks = [];
      this.onsetCount = 0;
    }
    this.isAssistantSpeaking = next;
    if (!next) {
      this.bargeFrames = 0;
    }
  }

  setPaused(paused) {
    this.paused = Boolean(paused);
    if (paused) {
      this._resetSpeechBuffer();
      this.preRollChunks = [];
      this.preRollSamples = 0;
    }
  }

  _resetSpeechBuffer() {
    this.inSpeech = false;
    this.speechChunks = [];
    this.speechSamples = 0;
    this.speechStartedAt = 0;
    this.lastVoiceAt = 0;
    this.voicedFrames = 0;
    this.peakRms = 0;
    this.onsetChunks = [];
    this.onsetCount = 0;
    this.bargeFrames = 0;
  }

  _appendPreRoll(chunkNative) {
    this.preRollChunks.push(chunkNative);
    this.preRollSamples += chunkNative.length;
    while (this.preRollSamples > this.maxPreRollSamples && this.preRollChunks.length > 1) {
      const removed = this.preRollChunks.shift();
      this.preRollSamples -= removed.length;
    }
  }

  _beginSpeech(now, extraChunks = [], initialRms = 0) {
    this.inSpeech = true;
    this.speechStartedAt = now;
    this.lastVoiceAt = now;
    this.voicedFrames = extraChunks.length || 1;
    this.peakRms = initialRms;
    this.speechChunks = [...this.preRollChunks, ...extraChunks];
    let total = this.preRollSamples;
    for (const c of extraChunks) {
      total += c.length;
    }
    this.speechSamples = total;
    this.preRollChunks = [];
    this.preRollSamples = 0;
    this.onsetChunks = [];
    this.onsetCount = 0;
    this.onSpeechStart?.();
  }

  _flushUtterance() {
    const chunks = this.speechChunks;
    const totalSamples = this.speechSamples;
    const voiced = this.voicedFrames;
    const peak = this.peakRms;
    const floor = this.noiseFloor;
    this._resetSpeechBuffer();

    const durationMs = (totalSamples / this.sourceRate) * 1000;
    // Require genuine sustained vocal energy so background noise/clicks never trigger phantom Whisper phrases
    if (durationMs < 260 || voiced < 5 || peak < Math.max(0.028, floor * 3.2)) {
      return;
    }

    const mergedNative = new Float32Array(totalSamples);
    let offset = 0;
    for (const chunk of chunks) {
      mergedNative.set(chunk, offset);
      offset += chunk.length;
    }

    const pcm16k = downsampleContiguousTo16k(mergedNative, this.sourceRate);
    const wavBytes = encodePcm16Wav(pcm16k, TARGET_SAMPLE_RATE);
    const base64 = uint8ToBase64(wavBytes);
    this.onUtterance?.({
      audioBase64: base64,
      mimeType: "audio/wav",
      filename: "duplex_turn.wav",
      durationMs: Math.round(durationMs),
    });
  }

  async start() {
    if (!navigator.mediaDevices?.getUserMedia) {
      throw new Error("Microphone capture is unavailable in this browser.");
    }

    this.stream = await navigator.mediaDevices.getUserMedia({
      audio: {
        echoCancellation: true,
        noiseSuppression: true,
        autoGainControl: false,
        channelCount: 1,
      },
    });

    const AudioCtx = window.AudioContext || window.webkitAudioContext;
    this.ctx = new AudioCtx();
    if (this.ctx.state === "suspended") {
      await this.ctx.resume();
    }

    this.sourceRate = this.ctx.sampleRate || 48000;
    this.maxPreRollSamples = Math.round(this.sourceRate * 0.35);
    this.warmupUntil = performance.now() + 320;

    this.source = this.ctx.createMediaStreamSource(this.stream);
    this.processor = this.ctx.createScriptProcessor(1024, 1, 1);
    this.muteGain = this.ctx.createGain();
    this.muteGain.gain.value = 0;

    this.processor.onaudioprocess = (event) => {
      if (this.closed || this.paused) {
        return;
      }

      const rawInput = event.inputBuffer.getChannelData(0);
      let sum = 0;
      for (let i = 0; i < rawInput.length; i += 1) {
        sum += rawInput[i] * rawInput[i];
      }
      const rms = Math.sqrt(sum / rawInput.length);
      this.onLevel?.(Math.min(1, rms * 8));

      const now = performance.now();
      if (now < this.warmupUntil) {
        this.noiseFloor = Math.max(0.004, Math.min(0.025, this.noiseFloor * 0.8 + rms * 0.2));
        return;
      }

      const chunkCopy = new Float32Array(rawInput);

      if (!this.inSpeech) {
        if (this.isAssistantSpeaking) {
          // Do not keep F.R.I.D.A.Y.'s speaker bleed in pre-roll
          const bargeThreshold = Math.max(0.085, this.noiseFloor * 5.0);
          if (rms >= bargeThreshold) {
            this.onsetChunks.push(chunkCopy);
            this.bargeFrames += 1;
            if (this.bargeFrames >= 3) {
              const captured = this.onsetChunks;
              this.bargeFrames = 0;
              this.isAssistantSpeaking = false;
              this.preRollChunks = [];
              this.preRollSamples = 0;
              this.onBargeIn?.();
              this._beginSpeech(now, captured, rms);
            }
          } else {
            this.bargeFrames = 0;
            this.onsetChunks = [];
          }
          return;
        }

        if (now < this.echoCooldownUntil) {
          return;
        }

        const startThreshold = Math.max(0.02, this.noiseFloor * 2.8);
        if (rms >= startThreshold) {
          this.onsetChunks.push(chunkCopy);
          this.onsetCount += 1;
          if (this.onsetCount >= 3) {
            const captured = this.onsetChunks;
            this._beginSpeech(now, captured, rms);
          }
        } else {
          if (this.onsetChunks.length > 0) {
            for (const c of this.onsetChunks) {
              this._appendPreRoll(c);
            }
            this.onsetChunks = [];
            this.onsetCount = 0;
          }
          this._appendPreRoll(chunkCopy);
          this.noiseFloor = Math.max(0.003, Math.min(0.025, this.noiseFloor * 0.96 + rms * 0.04));
        }
        return;
      }

      // Currently capturing confirmed user speech
      this.speechChunks.push(chunkCopy);
      this.speechSamples += chunkCopy.length;
      if (rms > this.peakRms) {
        this.peakRms = rms;
      }

      const continueThreshold = Math.max(0.014, this.noiseFloor * 2.0);
      if (rms >= continueThreshold) {
        this.lastVoiceAt = now;
        this.voicedFrames += 1;
      }

      const silenceMs = now - this.lastVoiceAt;
      const elapsedMs = now - this.speechStartedAt;
      if ((silenceMs >= 560 && this.voicedFrames >= 5) || elapsedMs >= 15000) {
        this._flushUtterance();
      }
    };

    this.source.connect(this.processor);
    this.processor.connect(this.muteGain);
    this.muteGain.connect(this.ctx.destination);
  }

  close() {
    this.closed = true;
    this._resetSpeechBuffer();
    this.preRollChunks = [];
    this.preRollSamples = 0;
    if (this.processor) {
      this.processor.onaudioprocess = null;
      this.processor.disconnect();
      this.processor = null;
    }
    if (this.source) {
      this.source.disconnect();
      this.source = null;
    }
    if (this.muteGain) {
      this.muteGain.disconnect();
      this.muteGain = null;
    }
    if (this.stream) {
      this.stream.getTracks().forEach((track) => track.stop());
      this.stream = null;
    }
    if (this.ctx && this.ctx.state !== "closed") {
      this.ctx.close().catch(() => {});
      this.ctx = null;
    }
  }
}
