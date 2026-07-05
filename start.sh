#!/bin/bash

# --- Diagnostic section ---
echo "=== start.sh diagnostic ===" > /tmp/uvicorn.log
echo "Working dir: $(pwd)" >> /tmp/uvicorn.log
echo "--- /code ---" >> /tmp/uvicorn.log
ls -la /code >> /tmp/uvicorn.log
echo "--- /.agents ---" >> /tmp/uvicorn.log
ls -la /.agents/skills/ >> /tmp/uvicorn.log 2>&1
echo "--- filter scripts ---" >> /tmp/uvicorn.log
ls /.agents/skills/retrieving_defibrillators/scripts/ >> /tmp/uvicorn.log 2>&1

# Test Python import before launching uvicorn
echo "--- import test ---" >> /tmp/uvicorn.log
/code/.venv/bin/python -c "
import sys
sys.path.insert(0, '/.agents/skills/retrieving_defibrillators/scripts')
sys.path.insert(0, '/.agents/skills/retrieving_er_clinics/scripts')
sys.path.insert(0, '/.agents/skills/retrieving_health_centers/scripts')
sys.path.insert(0, '/.agents/skills/retrieving_pharmacies/scripts')
from filter_defibrillators import get_closest_defibrillators
from filter_pac import get_closest_pac
from filter_health_centers import get_closest_health_centers
from filter_pharmacies import get_closest_pharmacies_and_dispensaries
print('All imports OK')
" >> /tmp/uvicorn.log 2>&1

echo "--- launching uvicorn ---" >> /tmp/uvicorn.log

# Start the FastAPI agent in the background on port 8000
/code/.venv/bin/python -u -m uvicorn app.fast_api_app:app --host 127.0.0.1 --port 8000 >> /tmp/uvicorn.log 2>&1 &
UVICORN_PID=$!
echo "uvicorn PID: $UVICORN_PID" >> /tmp/uvicorn.log

# Wait for the ADK uvicorn server to be ready (up to 60 seconds)
echo "--- waiting for ADK agent to be ready ---" >> /tmp/uvicorn.log
ADK_READY=false
for i in $(seq 1 30); do
    if kill -0 $UVICORN_PID 2>/dev/null && curl -sf http://127.0.0.1:8000/ > /dev/null 2>&1; then
        ADK_READY=true
        echo "ADK agent is ready after ${i}x2 seconds" >> /tmp/uvicorn.log
        break
    fi
    echo "Waiting for ADK... attempt $i/30" >> /tmp/uvicorn.log
    sleep 2
done

if [ "$ADK_READY" = false ]; then
    echo "ERROR: ADK agent did not become ready in 60 seconds!" >> /tmp/uvicorn.log
    cat /tmp/uvicorn.log
    exit 1
fi

# Start the Flask backend API in the foreground (Cloud Run uses PORT env var)
export PORT=${PORT:-8080}
echo "Starting Flask Backend API on port ${PORT}..."
/code/.venv/bin/python health-ui-app/app.py
