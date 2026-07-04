import os
import json
import logging
from flask import Flask, render_template, request, jsonify
from flask_cors import CORS
import httpx
from google import genai
from google.genai import types
import google.auth

app = Flask(__name__)
CORS(app)
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize Gemini Client for audio transcription
try:
    _, project_id = google.auth.default()
    os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"
    os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
    os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
    genai_client = genai.Client()
    logger.info("Gemini Client successfully initialized for transcription.")
except Exception as e:
    genai_client = None
    logger.warning(f"Could not initialize Gemini Client: {e}. Transcription may fail.")

# ADK Agent endpoint (assumes running local server on port 8000)
AGENT_URL = "http://localhost:8000/run_sse"

@app.route("/")
def index():
    return render_template("index.html")

@app.route("/transcribe", methods=["POST"])
def transcribe():
    """Transcribes uploaded audio bytes using Gemini."""
    if not genai_client:
        return jsonify({"error": "Gemini client is not configured on the backend."}), 500

    if "audio" not in request.files:
        return jsonify({"error": "No audio file found in request."}), 400

    audio_file = request.files["audio"]
    audio_bytes = audio_file.read()

    try:
        # Request Gemini to transcribe the audio data
        response = genai_client.models.generate_content(
            model="gemini-2.5-flash",
            contents=[
                types.Part.from_bytes(
                    data=audio_bytes,
                    mime_type="audio/webm"
                ),
                "Transcribe this audio recording into clear text. Only return the transcribed text, nothing else. If it is empty or just background noise, return nothing."
            ]
        )
        transcription = response.text.strip() if response.text else ""
        return jsonify({"text": transcription})
    except Exception as e:
        logger.error(f"Error during audio transcription: {e}")
        return jsonify({"error": f"Transcription error: {str(e)}"}), 500

@app.route("/query", methods=["POST"])
def query_agent():
    """Proxies the request to the running ADK agent endpoint."""
    data = request.json or {}
    message = data.get("message", "")
    lat = data.get("latitude")
    lon = data.get("longitude")

    if lat is None or lon is None:
        return jsonify({"error": "Latitude and Longitude coordinates are required."}), 400

    # Payload matching the WorkflowInput schema
    payload = {
        "message": message,
        "latitude": float(lat),
        "longitude": float(lon)
    }

    try:
        with httpx.Client(timeout=60.0) as client:
            # We first need to create a session if one is not provided
            # Standard ADK run flow:
            session_response = client.post("http://localhost:8000/apps/app/users/ui-user/sessions")
            if session_response.status_code != 200:
                return jsonify({"error": f"Failed to create agent session: {session_response.text}"}), 500
            
            session_id = session_response.json().get("id")
            
            # Send message query to session running SSE
            logger.info(f"Querying ADK Agent with payload: {payload}")
            run_response = client.post(
                "http://localhost:8000/run_sse?app_name=app",
                json={
                    "app_name": "app",
                    "user_id": "ui-user",
                    "session_id": session_id,
                    "new_message": {
                        "role": "user",
                        "parts": [{"text": json.dumps(payload)}]
                    }
                }
            )
            
            if run_response.status_code != 200:
                return jsonify({"error": f"Agent query failed: {run_response.text}"}), 500

            # ADK /run_sse returns SSE events. Let's parse them to find the final text or tool outputs.
            events_text = run_response.text
            final_text = ""
            
            # Very basic extraction of text content from the SSE events response
            for line in events_text.splitlines():
                if line.startswith("data:"):
                    try:
                        event_data = json.loads(line[5:])
                        author = event_data.get("author")
                        path = event_data.get("nodeInfo", {}).get("path", "")
                        # Only display text content from the response agent or unrelated handler
                        if author == "response_agent" or "unrelated_handler" in path:
                            content = event_data.get("content", {})
                            parts = content.get("parts", [])
                            for part in parts:
                                if "text" in part:
                                    final_text += part["text"]
                    except Exception:
                        continue

            if not final_text:
                final_text = "The agent did not return a text response, but the query completed."

            return jsonify({"response": final_text})

    except httpx.ConnectError:
        return jsonify({
            "error": "Could not connect to the ADK agent. Please verify that the ADK server is running locally (e.g. `uv run python app/fast_api_app.py` in the public-health-agent directory)."
        }), 503
    except Exception as e:
        logger.error(f"Error querying agent: {e}")
        return jsonify({"error": f"Internal server error: {str(e)}"}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

