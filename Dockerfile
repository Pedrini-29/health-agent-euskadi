FROM python:3.12-slim

RUN pip install --no-cache-dir uv==0.8.13

WORKDIR /code

# Copy the agent's package files
COPY ./public-health-agent/pyproject.toml ./public-health-agent/README.md ./public-health-agent/uv.lock* ./

# Copy the agent's app directory
COPY ./public-health-agent/app ./app

# Sync the agent dependencies
RUN uv sync --frozen

# Install Flask dependencies into the same uv virtual environment
RUN uv pip install flask httpx flask-cors

# Copy the health web app folder
COPY ./health-ui-app ./health-ui-app

# Copy the startup script
COPY ./start.sh ./start.sh
RUN chmod +x ./start.sh

# Cloud Run routes incoming requests to port 8080 by default
EXPOSE 8080

CMD ["./start.sh"]
