"""
FRIDAY Voice Assistant - Pure REST API Backend
"""

from datetime import datetime
import os
import traceback

from flask import Flask, jsonify, request
from flask_cors import CORS

from friday.assistant import (
    AUTOMATIONS_AVAILABLE,
    ENHANCED_AVAILABLE,
    FEATURES_AVAILABLE,
    FRIDAYAssistant,
)

app = Flask(__name__)
CORS(app)

assistant = FRIDAYAssistant()


@app.route("/api/process_command", methods=["POST"])
def process_command():
    """Process a voice/text command."""
    try:
        data = request.get_json(silent=True) or {}
        command = str(data.get("command", "")).strip()
        timezone = data.get("timezone")

        if not command:
            return jsonify({"success": False, "error": "No command provided"}), 400

        response = assistant.process_command(command, timezone=timezone)

        return jsonify({
            "success": True,
            "response": response,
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
