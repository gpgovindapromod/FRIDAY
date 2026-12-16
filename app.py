"""
FRIDAY Voice Assistant - Pure REST API Backend
"""

from datetime import datetime
import os
import traceback

from flask import Flask, jsonify, request
from flask_cors import CORS
from flask_limiter import Limiter
from flask_limiter.util import get_remote_address
from werkzeug.middleware.proxy_fix import ProxyFix

from friday.assistant import (
    AUTOMATIONS_AVAILABLE,
    ENHANCED_AVAILABLE,
    FEATURES_AVAILABLE,
    FRIDAYAssistant,
)

app = Flask(__name__)
app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
CORS(app, origins=["https://friday-eight-sigma.vercel.app", "http://localhost:5173"])
limiter = Limiter(
    get_remote_address,
    app=app,
    default_limits=["20/minute"],
    storage_uri="memory://",
)

assistant = FRIDAYAssistant()


@app.route("/api/process_command", methods=["POST"])
def process_command():
    """Process a voice/text command."""
    try:
        data = request.get_json(silent=True) or {}
        command = str(data.get("command", "")).strip()[:300]
        timezone = data.get("timezone")
        coords = data.get("coords")

        if not command:
            return jsonify({"success": False, "error": "No command provided"}), 400

        result = assistant.process_command(command, timezone=timezone, coords=coords)
        if isinstance(result, str):
            result = {"reply": result}

        return jsonify({
            "success": True,
            "response": result["reply"],
            "action": result.get("action"),
            "timestamp": datetime.now().isoformat(),
        })
    except Exception as e:
        print(f"API Error: {e}")
        print(traceback.format_exc())
        return jsonify({"success": False, "error": f"Server error: {e}"}), 500


@app.route("/api/health", methods=["GET"])
def health_check():
    """Health check endpoint."""
    return jsonify({
        "status": "healthy",
        "features_available": FEATURES_AVAILABLE,
        "automations_available": AUTOMATIONS_AVAILABLE,
        "enhanced_available": ENHANCED_AVAILABLE,
        "timestamp": datetime.now().isoformat(),
    })


if __name__ == "__main__":
    debug_mode = os.environ.get("FLASK_DEBUG", "false").lower() == "true"
    port = int(os.environ.get("PORT", 5000))

    print("=" * 70)
    print("🤖 FRIDAY Voice Assistant API Server Starting...")
    print("=" * 70)
    print(f"🔌 API Base URL: http://localhost:{port}/api")
    print(f"✅ Features: {'Available' if FEATURES_AVAILABLE else 'Not Available'}")
    print(f"✅ Automations: {'Available' if AUTOMATIONS_AVAILABLE else 'Not Available'}")
    print(f"✅ Enhanced features: {'Available' if ENHANCED_AVAILABLE else 'Not Available'}")
    print("=" * 70)

    app.run(debug=debug_mode, host="0.0.0.0", port=port, threaded=True)
