function resolveWsUrl(apiBase, token) {
  let baseUrl;
  if (apiBase) {
    baseUrl = new URL(apiBase, window.location.origin);
  } else {
    baseUrl = new URL(window.location.origin);
  }
  baseUrl.protocol = baseUrl.protocol === "https:" ? "wss:" : "ws:";
  baseUrl.pathname = `${baseUrl.pathname.replace(/\/$/, "")}/ws/assistant`;
  if (token) {
    baseUrl.searchParams.set("token", token);
  }
  return baseUrl.toString();
}

/**
 * Resilient full-duplex WebSocket client for /ws/assistant with ping keepalive and auto-reconnect.
 */
export class DuplexSessionClient {
  constructor({ apiBase = "", token = "", onEvent, onConnectionChange } = {}) {
    this.apiBase = apiBase;
    this.token = token;
    this.onEvent = onEvent;
    this.onConnectionChange = onConnectionChange;

    this.ws = null;
    this.closed = false;
    this.pingTimer = null;
    this.reconnectTimer = null;
    this.reconnectDelayMs = 1000;
  }

  isOpen() {
    return this.ws !== null && this.ws.readyState === WebSocket.OPEN;
  }

  connect() {
    if (this.closed) {
      return;
    }
    if (this.ws && (this.ws.readyState === WebSocket.OPEN || this.ws.readyState === WebSocket.CONNECTING)) {
      return;
    }

    const url = resolveWsUrl(this.apiBase, this.token);
    const ws = new WebSocket(url);
    this.ws = ws;

    ws.onopen = () => {
      if (this.closed) {
        ws.close();
        return;
      }
      this.reconnectDelayMs = 1000;
      this.onConnectionChange?.(true);
      this._startPing();
    };

    ws.onmessage = (event) => {
      try {
        const data = JSON.parse(event.data);
        this.onEvent?.(data);
      } catch {
        // Ignore malformed non-JSON frame
      }
    };

    ws.onerror = () => {
      this.onConnectionChange?.(false);
    };

    ws.onclose = () => {
      this._stopPing();
      this.onConnectionChange?.(false);
      if (!this.closed) {
        const waitMs = this.reconnectDelayMs;
        this.reconnectDelayMs = Math.min(8000, this.reconnectDelayMs * 2);
        this.reconnectTimer = window.setTimeout(() => this.connect(), waitMs);
      }
    };
  }

  _startPing() {
    this._stopPing();
    this.pingTimer = window.setInterval(() => {
      this.send({ type: "ping" });
    }, 25000);
  }

  _stopPing() {
    if (this.pingTimer) {
      window.clearInterval(this.pingTimer);
      this.pingTimer = null;
    }
  }

  send(payload) {
    if (!this.isOpen()) {
      return false;
    }
    this.ws.send(JSON.stringify(payload));
    return true;
  }

  sendBargeIn() {
    return this.send({ type: "barge_in" });
  }

  sendAudioTurn({
    turnId,
    audioBase64,
    filename = "duplex_turn.wav",
    mimeType = "audio/wav",
    conversationId = null,
    model = "auto",
    platform = "web",
    timezone = Intl.DateTimeFormat().resolvedOptions().timeZone,
    coords = null,
    speak = true,
    voiceName = "Charon",
  }) {
    return this.send({
      type: "audio_turn",
      turn_id: turnId,
      audio_base64: audioBase64,
      filename,
      mime_type: mimeType,
      conversation_id: conversationId,
      model,
      platform,
      timezone,
      coords,
      capabilities: ["speech_output", "tool_calling", "full_duplex", "notifications"],
      speak,
      voice_name: voiceName,
    });
  }

  sendTextTurn({
    turnId,
    command,
    conversationId = null,
    model = "auto",
    platform = "web",
    timezone = Intl.DateTimeFormat().resolvedOptions().timeZone,
    coords = null,
    images = [],
    speak = true,
    voiceName = "Charon",
  }) {
    return this.send({
      type: "text_turn",
      turn_id: turnId,
      command,
      conversation_id: conversationId,
      model,
      platform,
      timezone,
      coords,
      images,
      capabilities: ["speech_output", "tool_calling", "full_duplex", "notifications"],
      speak,
      voice_name: voiceName,
    });
  }

  close() {
    this.closed = true;
    this._stopPing();
    if (this.reconnectTimer) {
      window.clearTimeout(this.reconnectTimer);
      this.reconnectTimer = null;
    }
    if (this.ws) {
      try {
        this.ws.close(1000, "Client closed");
      } catch {
        // Ignore close error
      }
      this.ws = null;
    }
    this.onConnectionChange?.(false);
  }
}
