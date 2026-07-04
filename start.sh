#!/bin/bash

# Start the FastAPI agent in the background on port 8000
echo "Starting FastAPI Agent on port 8000..."
uv run uvicorn app.fast_api_app:app --host 127.0.0.1 --port 8000 &

# Wait a moment for uvicorn to spin up
sleep 2

# Start the Flask backend API in the foreground on the port specified by Cloud Run (defaulting to 8080)
echo "Starting Flask Backend API on port ${PORT:-8080}..."
uv run python health-ui-app/app.py
