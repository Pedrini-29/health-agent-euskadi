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
AGENT_URL = "http://127.0.0.1:8000/run_sse"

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
        with httpx.Client(timeout=90.0) as client:
            # Create a new ADK session for this request
            session_response = client.post(
                "http://127.0.0.1:8000/apps/app/users/ui-user/sessions",
                json={}
            )
            if session_response.status_code not in (200, 201):
                return jsonify({"error": f"Failed to create agent session: {session_response.text}"}), 500

            session_id = session_response.json().get("id")
            logger.info(f"Created ADK session: {session_id}")

            # Send message to ADK using streaming SSE endpoint
            logger.info(f"Querying ADK Agent with payload: {payload}")
            final_text = ""

            with client.stream(
                "POST",
                "http://127.0.0.1:8000/run_sse",
                json={
                    "app_name": "app",
                    "user_id": "ui-user",
                    "session_id": session_id,
                    "new_message": {
                        "role": "user",
                        "parts": [{"text": json.dumps(payload)}]
                    }
                },
                timeout=90.0
            ) as run_response:
                if run_response.status_code not in (200, 201):
                    body = run_response.read().decode("utf-8", errors="replace")
                    return jsonify({"error": f"Agent query failed ({run_response.status_code}): {body}"}), 500

                # Parse SSE events line by line from the stream
                for line in run_response.iter_lines():
                    if not line.startswith("data:"):
                        continue
                    raw = line[5:].strip()
                    if not raw or raw == "[DONE]":
                        continue
                    try:
                        event_data = json.loads(raw)
                        node_path = event_data.get("nodeInfo", {}).get("path", "")
                        error_msg = event_data.get("errorMessage", "")
                        if error_msg:
                            logger.error(f"ADK agent error at {node_path!r}: {error_msg}")
                            continue
                        # Only capture text from the final output nodes:
                        # response_agent (healthcare queries) and unrelated_handler (off-topic)
                        is_output_node = "response_agent" in node_path or "unrelated_handler" in node_path
                        if not is_output_node:
                            continue
                        content = event_data.get("content", {})
                        parts = content.get("parts", []) if content else []
                        for part in parts:
                            if "text" in part:
                                final_text += part["text"]
                    except Exception as parse_err:
                        logger.warning(f"Failed to parse SSE line: {line!r} — {parse_err}")
                        continue

            if not final_text:
                final_text = "The agent did not return a text response, but the query completed."

            return jsonify({"response": final_text})

    except httpx.ConnectError:
        uvicorn_log = ""
        if os.path.exists("/tmp/uvicorn.log"):
            try:
                with open("/tmp/uvicorn.log", "r") as log_file:
                    uvicorn_log = log_file.read()
            except Exception as read_err:
                uvicorn_log = f"Failed to read uvicorn log: {str(read_err)}"
        
        return jsonify({
            "error": "Could not connect to the ADK agent.",
            "details": "The Flask backend was unable to reach the loopback FastAPI agent on 127.0.0.1:8000.",
            "uvicorn_log": uvicorn_log
        }), 503
    except Exception as e:
        logger.error(f"Error querying agent: {e}")
        return jsonify({"error": f"Internal server error: {str(e)}"}), 500

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    app.run(host="0.0.0.0", port=port)

