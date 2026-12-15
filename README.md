# FRIDAY Voice Assistant

FRIDAY is a Flask-based AI voice and text personal assistant with a modern web interface and a modular Python backend.

## Project Structure

```text
minor/
├── app.py                  # Flask web server & API entry point
├── requirements.txt        # Python dependencies
├── friday_data.db          # SQLite database (auto-created at runtime)
├── friday/                 # Core assistant package
│   ├── __init__.py
│   ├── assistant.py        # FRIDAYAssistant command router
│   ├── features.py         # Search, weather, Wikipedia, math, news
│   ├── automations.py      # Reminders, dictionary, sentiment, unit conversion
│   └── enhanced.py         # Notes, tasks, contacts, stocks, crypto, system info
├── frontend/               # React + Vite + Framer Motion UI
│   └── src/
│       ├── App.jsx
│       ├── index.css
│       └── components/VoiceOrb.jsx
└── tests/                  # Unit tests
    └── test_assistant.py
```

## Setup & Installation

1. **Create and activate a virtual environment** (recommended):
   ```bash
   python -m venv venv
   # Windows:
   venv\Scripts\activate
   # macOS/Linux:
   source venv/bin/activate
   ```

2. **Install dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Configure environment variables** (optional):
   - `OPENWEATHER_API_KEY`: Your OpenWeatherMap API key for weather queries.
   - `FLASK_DEBUG`: Set to `true` to enable Flask debug mode (default: `false`).
   - `PORT`: Server port (default: `5000`).

## Running the Application (Isolated Frontend & Backend)

1. **Start the Flask API Backend** (port `5000`):
   ```bash
   python app.py
   ```
   API Base URL: `http://localhost:5000/api`

2. **Start the React Frontend** (port `5173`):
   ```bash
   cd frontend
   npm install
   npm run dev
   ```
   Open [http://localhost:5173](http://localhost:5173).  
   *(Optional: set `VITE_API_URL` in `frontend/.env` to point to a different backend URL; defaults to `http://localhost:5000`.)*

## API Endpoints

- `POST /api/process_command` — Process a JSON command `{"command": "..."}`
- `GET /api/health` — Health check and module availability status

## Running Tests

```bash
python -m unittest discover -s tests
```
