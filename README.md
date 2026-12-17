# F.R.I.D.A.Y. Enterprise AI Assistant (Web + Android)

F.R.I.D.A.Y. is a cross-platform AI personal assistant built with an enterprise FastAPI backend, a multi-model LLM router (Google Gemini, Groq, OpenRouter, Mistral, Cloudflare Workers AI, OpenAI, Anthropic, and local Ollama), a React + Vite PWA Web Cockpit, and a native Android (Kotlin + Jetpack Compose) application.

## Architecture

```text
FRIDAY/
├── backend/
│   ├── main.py                      # Hardened FastAPI entrypoint (security headers, CORS, audit logs)
│   └── app/
│       ├── core/                    # Config (fail-closed prod secrets), JWT/PBKDF2/SSRF security, JSON logging
│       ├── api/                     # Auth dependencies, sliding-window rate limiters, REST/SSE/WS routes
│       ├── ai/                      # Multi-model router, provider adapters, media AI, prompt-hardened orchestrator
│       ├── services/                # SQLite + semantic vector memory, info retrieval, utilities, offline fallback
│       └── tools/                   # JSON-Schema tool registry with URL/phone/package validation & confirmation gates
├── frontend/                        # React 19 + Vite PWA Web Cockpit (voice orb, SSE streaming, vision, Vault)
├── android/                         # Native Kotlin + Jetpack Compose Android App + VoiceInteractionService
├── tests/                           # Security, unit, and orchestration tests
├── Procfile / render.yaml           # Production ASGI deployment configuration
└── requirements.txt                 # Python dependencies
```

## Setup & Running

### 1. Backend (`backend.main:app`)

```bash
python -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
# Production requires: FRIDAY_ENV=production and a strong >=32-char FRIDAY_JWT_SECRET
uvicorn backend.main:app --host 0.0.0.0 --port 8080 --reload
```

### 2. Web Frontend (`frontend/`)

```bash
cd frontend
npm install
npm run dev
```

### 3. Native Android (`android/`)

Open `android/` in Android Studio (JDK 17+, Android SDK 35). Remote connections require HTTPS via `network_security_config.xml`; local emulator HTTP (`10.0.2.2:8080`) is scoped to local development hosts only.

## Verification

```bash
python3 -m unittest discover -s tests -v
```
