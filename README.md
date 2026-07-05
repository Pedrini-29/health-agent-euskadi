# Health Agent Euskadi 🩺

Welcome to **Health Agent Euskadi**, an intelligent gravity-sorting and local health resource locator assistant customized for the Basque Country (Euskadi), Spain. 

This repository houses a full-stack application composed of a modern web interface (Flask proxy) and a graph-based agent workflow backend built using the **Google Agent Development Kit (ADK)**.

---

## 📋 Project Information

*   **Author:** Lorenzo Pedrini
*   **Context:** Capstone project for the **AI Agents: Intensive Vibe Coding Capstone Project**
*   **Target Region:** Basque Country (Euskadi), Spain
*   **Core Tech Stack:** Google ADK, FastAPI, Python 3.12, Flask, HTML5, CSS3, JavaScript (Vanilla), Google GenAI SDK (Gemini)

---

## 🎯 Project Overview & Purpose

In emergency and medical situations, seconds count, and finding the right care tier is critical. **Health Agent Euskadi** serves two primary goals:

1.  **Triage/Gravity Sorting**: Classifies incoming health inquiries or descriptions into one of four distinct gravity levels (1 to 4).
2.  **Location-Based Resource Discovery**: Detects the user's location (via GPS or manually inputted coordinates) and dynamically queries regional database services to locate the single nearest facility relevant to their category, complete with an **isolated, clickable Google Maps directions link**.

### Gravity Triage & Resource Routing Matrix

| Gravity Category | Description | Routed Resource | Skill / Database Queried |
| :--- | :--- | :--- | :--- |
| **Criteria 1: Life-Threatening Emergency** | Cardiac arrest, unconsciousness, severe bleeding, drowning. | **Defibrillators (AED/DAE)** | `retrieving-defibrillators` |
| **Criteria 2: Major Non-Life-Threatening** | Supposed fractures, deep cuts, second/third-degree burns. | **Emergency Rooms / PAC clinics** | `retrieving-er-clinics` |
| **Criteria 3: Minor Health Issue** | Small wounds, first-degree burns, mild illness. | **Primary Health Centers** | `retrieving-health-centers` |
| **Criteria 4: General Health Query** | Trivial queries, finding medicine, skin rashes. | **Pharmacies & Dispensaries** | `retrieving-pharmacies` |

> [!NOTE]
> Queries falling under **Criteria 5** (non-healthcare topics) are immediately flagged and handled politely, advising the user that the query is out of scope.

### Key Application Features
*   🎙️ **Voice Recognition**: Allows the user to record an audio statement directly in the web app, which is transcribed using `gemini-2.5-flash` on the backend.
*   📍 **Dual Location Modes**: Supports **Operational Mode** (HTML5 Geolocation API live tracking) and **Testing Mode** (manual overrides for custom latitude/longitude simulation).
*   🚀 **Rich, Modern UI**: Dark-themed, glassmorphic layout optimized for quick mobile/desktop reading under pressure.
*   ⚡ **Structured, High-Priority Layout**: Crucial instructions are highlighted in **bold** and listed as bullet points. The location map link is isolated on its own line for immediate scannability.

---

## 🏗️ Architecture

The application runs a **combined loopback model** when deployed to Cloud Run or run locally:

```
[ Web Browser ]
      │ (HTTPS / Geolocation / WebM Audio)
      ▼
┌────────────────────────────────────────────────────────┐
│ Cloud Run Container / Local Host                       │
│                                                        │
│   [ Flask UI Web Server ] (Port 8080)                  │
│             │                                          │
│             │ Proxy /query (SSE Stream)                │
│             ▼                                          │
│   [ FastAPI ADK Agent Server ] (Port 8000 / Loopback)  │
│             │                                          │
│             └─► Graph Workflow execution:              │
│                 Init ➔ Sort Agent ➔ Response Agent    │
│                                                        │
└────────────────────────────────────────────────────────┘
```

---

## 💻 Offline / Local Development Guide

To run this application locally on your machine:

### 1. Prerequisites
*   Python 3.12+ (managed preferably via `uv` or standard virtual environments)
*   Google Cloud CLI (`gcloud`) installed and configured with credentials that have access to Vertex AI services.
*   An active Google Cloud project.

### 2. Authentication Setup
Ensure your local terminal has access to your GCP project:
```bash
gcloud auth login
gcloud auth application-default login
gcloud config set project YOUR_PROJECT_ID
```

### 3. Run the ADK Agent (FastAPI Backend)
The backend runs inside the `public-health-agent` folder:

1.  Navigate to the agent directory:
    ```bash
    cd public-health-agent
    ```
2.  Install dependencies and create virtual environment:
    ```bash
    uv sync
    ```
3.  Launch the FastAPI server on port 8000:
    ```bash
    uv run uvicorn app.fast_api_app:app --host 127.0.0.1 --port 8000
    ```

### 4. Run the Web Interface (Flask Frontend)
The frontend web app runs inside the `health-ui-app` folder:

1.  Open a new terminal window at the project root.
2.  Navigate to the Flask directory:
    ```bash
    cd health-ui-app
    ```
3.  Activate the virtual environment created by the agent or set up a local one, and install the Flask dependencies:
    ```bash
    pip install -r requirements.txt
    ```
4.  Launch the Flask app on port 8080:
    ```bash
    python app.py
    ```
5.  Access the web interface at `http://127.0.0.1:5000` (or the port specified in console output).

---

## ☁️ Cloud Deployment Guide (Cloud Run)

The application compiles into a single Docker image containing both Flask (facing the internet) and FastAPI ADK Agent (running locally on port 8000 inside the same container).

### 1. Required Google Cloud APIs
Make sure the following APIs are enabled in your target Google Cloud project:
```bash
gcloud services enable \
    cloudbuild.googleapis.com \
    secretmanager.googleapis.com \
    run.googleapis.com \
    aiplatform.googleapis.com \
    --project=YOUR_PROJECT_ID
```

### 2. IAM Configuration (CRITICAL)
The container runs under the identity of your default Compute engine service account or a custom service account. This identity **MUST** have the `Vertex AI User` role to generate content and call the models:

```bash
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:YOUR_COMPUTE_OR_CUSTOM_SA_EMAIL" \
  --role="roles/aiplatform.user"
```
> [!WARNING]
> Failing to grant the `roles/aiplatform.user` role to the execution service account will result in ADK workflow nodes failing with `aiplatform.endpoints.predict` permission errors.

### 3. Build the Container Image
We use **Google Cloud Build** to assemble the Docker container. An Artifact Registry repository formatted as `DOCKER` must be available in your target region (e.g., `us-east1`).

Run this command from the root of the project repository:
```bash
gcloud builds submit . \
  --tag REGION-docker.pkg.dev/YOUR_PROJECT_ID/YOUR_REPO_NAME/public-health-backend:latest \
  --project YOUR_PROJECT_ID
```

### 4. Deploy to Cloud Run
Deploy the newly built image using the following settings:

*   **Memory Limit**: At least `1Gi` (since it runs both Flask and FastAPI servers).
*   **Always-On**: Bypasses cold starts by keeping instances warm (`--min-instances 1`).

```bash
gcloud run deploy public-health-backend \
  --image REGION-docker.pkg.dev/YOUR_PROJECT_ID/YOUR_REPO_NAME/public-health-backend:latest \
  --region REGION \
  --memory 1Gi \
  --min-instances 1 \
  --max-instances 3 \
  --project YOUR_PROJECT_ID \
  --quiet
```

Once the deployment completes, it will output your **Service URL**. Open this URL in any mobile or desktop browser to access **Health Agent Euskadi** directly from the cloud!