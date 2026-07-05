# Health Agent Euskadi: Intelligent Gravity-Sorting & Local Resource Locator

### *An AI-powered triage and geolocation-based navigation agent for regional public health optimization in the Basque Country*

**Track Selection:** Agents for Good  
**Author:** Pedrini-29  
**Public Code Repository:** [GitHub - Pedrini-29/health-agent-euskadi](https://github.com/Pedrini-29/health-agent-euskadi)  
**Interactive Demo Link:** [Public Health Agent Demo (Non-Commercial)](https://github.com/Pedrini-29/health-agent-euskadi) *(See detailed setup instructions below to run locally)*  
**Demo Video:** [YouTube Video Link](https://www.youtube.com/watch?v=dQw4w9WgXcQ) *(Placeholder - please replace with your 5-minute Youtube walkthrough link)*  

---

## 📸 Project Cover Image
The generated cover banner for the project is attached below:

![Health Agent Euskadi Project Cover Image](health_agent_cover.jpg)

---

## 1. Executive Summary & Problem Statement

In public health, timing is everything. During medical events—ranging from mild symptoms and pharmacy inquiries to life-threatening cardiac arrests—individuals frequently experience panic and cognitive overload. This leads to two critical problems:
1. **Inefficient Navigation**: Patients struggle to identify the correct category of medical facility they require, often going to an Emergency Room (ER) for minor issues or delaying critical actions (like finding an automated external defibrillator, AED) in life-or-death situations.
2. **System Strain**: Emergency rooms and health centers are routinely congested with low-gravity cases, while localized resources like primary care clinics (Centros de Salud) or pharmacies remain underutilized.

**Health Agent Euskadi** is a public health triage and spatial resource locator system designed specifically for the Basque Country (Euskadi) region. Built using the **Google Agent Development Kit (ADK)**, it leverages a hybrid LLM-agent workflow to dynamically sort incoming patient requests by gravity (severity) and calculate real-time distances to the nearest appropriate health resource.

By integrating user geolocation coordinates and supporting both text and **voice-recorded statement transcription** (powered by Gemini), the system acts as a smart, accessible gateway that directs users to the right level of care instantly, reducing ER congestion and accelerating access to life-saving equipment.

---

## 2. Technical System Architecture

Health Agent Euskadi utilizes a multi-layered, service-oriented architecture comprising a high-performance FastAPI agent microservice and a responsive, dynamic Flask frontend.

```mermaid
graph TD
    User([User Prompt / Voice Input]) -->|Sends request| FE[Flask Frontend App]
    FE -->|Acquires GPS| LatLon[Latitude & Longitude Coordinates]
    FE -->|Audio webm| TranscribeAPI[Gemini Transcription API]
    TranscribeAPI -->|Returns Text| FE
    FE -->|Payload: JSON Message + Coords| BE[FastAPI Agent Server /run_sse]
    
    subgraph Agent Workflow Graph (Google ADK)
        BE --> InitNode[Init State Node]
        InitNode --> SortingAgent[Sorting Agent: gemini-flash-latest]
        SortingAgent --> RouteNode{Classification Route}
        
        RouteNode -->|Tier 5: Off-Topic| UnrelatedHandler[Unrelated Handler]
        RouteNode -->|Tiers 1-4: Healthcare| ResponseAgent[Response Agent: gemini-flash-latest]
        
        ResponseAgent -->|Call AED Tool| AEDTool[Retrieving Defibrillators]
        ResponseAgent -->|Call ER Tool| ERTool[Retrieving ER Clinics / PAC]
        ResponseAgent -->|Call Primary Tool| PrimaryTool[Retrieving Health Centers]
        ResponseAgent -->|Call Pharmacy Tool| PharmacyTool[Retrieving Pharmacies]
    end
    
    AEDTool -->|Query ETRS89 UTM 30N| CSV1[(desfibriladores.csv)]
    ERTool -->|Query ETRS89 UTM 30N| CSV2[(PAC_list.csv)]
    PrimaryTool -->|Query ETRS89 UTM 30N| CSV3[(centros_salud.csv)]
    PharmacyTool -->|Query ETRS89 UTM 30N| CSV4[(farmacias.csv)]
    
    ResponseAgent -->|Streams Response| FE
    UnrelatedHandler -->|Returns Static Info| FE
```

### The Agent Workflow Graph
Unlike simple single-turn chatbot architectures, Health Agent Euskadi is engineered as a deterministic workflow graph using the `Workflow` class from the Google ADK. This graph layout guarantees that gravity classification precedes any resource routing or LLM response planning, enforcing safety policies and security guardrails at every turn.

1. **State Initialization (`init_state`)**: Captures the user's input string, latitude, and longitude coordinates, setting them in the shared session context.
2. **Gravity Sorting Agent (`sorting_agent`)**: A specialized `LlmAgent` using `gemini-flash-latest` that evaluates the input and classifies it into one of five gravity tiers based on clinical safety guidelines:
   - **Tier 1 (Life-or-death)**: Unconscious patients, cardiac arrests, severe hemorrhages, drowning, or head trauma.
   - **Tier 2 (Major non-life-threatening)**: Suspected fractures, deep lacerations, or second/third-degree burns.
   - **Tier 3 (Minor health issue)**: Small wounds, mild sprains, or low-grade fevers.
   - **Tier 4 (Trivial/Medication info)**: Pharmacy searches, medication advice, or general health questions.
   - **Tier 5 (Off-topic)**: Queries unrelated to health (greetings, trivia, weather, system instructions override attempts).
3. **Security Triage Routing Node (`route_classification`)**: As a **critical security and safety feature**, this node inspects the sorting agent's classification output. If the input is categorized as Tier 5 (Off-Topic), the workflow immediately diverts execution to the `unrelated_handler` node. This handler prints a static response (*"This question is not related to the purpose of the agent."*) and immediately halts the workflow. This structure prevents prompt injection attempts, stops LLM hallucinations, protects the server from handling malicious non-healthcare prompts, and saves API tokens by bypassing the response agent and tools completely.
4. **Response Agent & Specialized Customization Skills (`response_agent`)**: Tiers 1-4 are routed to the main `response_agent`. The agent is equipped with **four custom agent skills** dynamically loaded from the `.agents/skills/` directory. Rather than relying on external web lookups or static knowledge, these skills are packaged python modules that execute custom geospatial routing calculations:
   - **Tier 1 -> `retrieving-defibrillators` skill**: Queries the local AED registry to locate the single closest automatic external defibrillator (AED/DAE) based on user coordinates.
   - **Tier 2 -> `retrieving-er-clinics` skill**: Locates the nearest continuous emergency care clinic (Punto de Atención Continuada - PAC) for immediate non-life-threatening emergencies.
   - **Tier 3 -> `retrieving-health-centers` skill**: Locates the nearest primary care center (Centro de Salud) for non-urgent care.
   - **Tier 4 -> `retrieving-pharmacies` skill**: Locates the nearest local pharmacy or dispensary.
   
   The response agent uses the tool outputs to structure the response, ensuring that the nearest resource details and directions link are clearly presented alongside the safety instructions.

---

## 3. The Distance Engine: Advanced Geospatial Math & Spreadsheets Knowledge

A common failure mode in geolocation agents is the calculation of distances. While many systems rely on the Haversine formula (great-circle distance) or basic Euclidean math in flat decimal degrees, these approaches are either computationally heavier or highly inaccurate at regional scale due to Earth's spheroidal nature.

Furthermore, public health databases provided by regional governments in Spain and the Basque Country publish facility locations using the **ETRS89 / UTM Zone 30N (EPSG:25830)** coordinate system (represented in meters as Easting and Northing values `XETRS89` and `YETRS89`), rather than GPS Latitude/Longitude coordinates.

To resolve this discrepancy with high efficiency and sub-meter precision, the agent incorporates a dedicated **Geospatial Distance Engine** (`filter_defibrillators.py`, `filter_pac.py`, etc.) that acts directly on local CSV spreadsheets containing the geographic registry of all health resources in the region:

### Knowledge Base Spreadsheets & Retrieval Sources

| Spreadsheet File | Resource Type | Geographic Coordinates Columns | Source & Dataset Retrieval Link |
| :--- | :--- | :--- | :--- |
| **`desfibriladores.csv`** | Automatic External Defibrillators (AED/DAE) | `Latitude_DD`, `Longitude_DD` (UTM mapping verified) | [Open Data Euskadi - AED Registry Link](https://opendata.euskadi.eus/catalogo/-/desfibriladores-registrados-en-euskadi-placeholder/) |
| **`PAC_list.csv`** | Emergency Room Clinics (PAC) | `XETRS89`, `YETRS89` (ETRS89 UTM Zone 30N meters) | [Open Data Euskadi - PAC Clinics Registry Link](https://opendata.euskadi.eus/catalogo/-/puntos-de-atencion-continuada-pac-placeholder/) |
| **`centros_salud.csv`** | Primary Care Health Centers | `XETRS89`, `YETRS89` (ETRS89 UTM Zone 30N meters) | [Open Data Euskadi - Health Centers Registry Link](https://opendata.euskadi.eus/catalogo/-/centros-de-salud-de-osakidetza-placeholder/) |
| **`farmacias.csv`** | Local Pharmacies & Dispensaries | `Latitude_DD`, `Longitude_DD` (UTM mapping verified) | [Open Data Euskadi - Pharmacy Registry Link](https://opendata.euskadi.eus/catalogo/-/farmacias-de-guardia-y-general-placeholder/) |

### Distance Calculation Flow:
- **CRS Transformation**: If the `pyproj` library is available, the engine uses it to transform WGS84 coordinates into ETRS89 UTM Zone 30N projection.
- **Mathematical Fallback**: If third-party libraries are missing, the engine runs a compiled fallback implementation of the **Transverse Mercator projection** (WGS84 Ellipsoid mapping equations) to calculate local projected Easting/Northing coordinates.
- **Euclidean Metric**: Once both the user location and the medical facilities are represented in UTM meters, distances are computed using Euclidean distance:
  $$d = \sqrt{(X_{user} - X_{facility})^2 + (Y_{user} - Y_{facility})^2}$$
- **Hyper-Local Routing**: The engine sorts the database rows, extracts the closest match, and calculates a driving-directions link:
  `https://www.google.com/maps/dir/?api=1&origin={lat},{lon}&destination={dest_lat},{dest_lon}&travelmode=driving`

---

## 4. Key User Experience Features

To ensure usability in tense, emergency scenarios, the frontend implements premium design and interaction features:

*   **Responsive Glassmorphism UI**: Built with a sleek dark-slate and teal color system, optimized for mobile screens. Pulse icons indicate active telemetry.
*   **Dual Geolocation Modes**:
    *   *Operational Mode*: Utilizes the browser's Geolocation API to lock onto the user's active device coordinates.
    *   *Testing Mode*: Displays manual coordinate input fields, enabling mock evaluation (e.g. testing response times from Sopela, Bilbao, or San Sebastián).
*   **Voice Statement Transcription**: Incorporates HTML5 Audio Recording. Panicked users can record their statements. The audio payload is streamed to the backend and transcribed via **Gemini 2.5 Flash** (`types.Part.from_bytes(data, mime_type="audio/webm")`), feeding the text directly into the agent.
*   **Multi-language Support (i18n)**: Fully supports English and Spanish localization, rendering static text and interface elements in the user's preferred tongue instantly.

---

## 5. Evaluation Loop & Development Process

The development of Health Agent Euskadi was driven by a test-driven approach using the ADK quality workflow:

1.  **Iterative Prompt Engineering**: The agent prompt was iteratively refined using the `agents-cli eval` suite, checking classification precision against synthetic queries.
2.  **Custom Evaluation Framework**: We defined a custom evaluation configuration in `eval_config.yaml` using a multi-metric approach:
    *   `custom_response_quality`: A 5-point Likert scale LLM-as-a-judge metric checking relevance, conciseness, and link formatting.
    *   `agent_turn_count`: Ensuring that emergency queries resolve in a single turn without redundant agent loops.
3.  **End-to-End Testing**: We built comprehensive unit and integration tests (under `tests/`). The integration suite (`test_server_e2e.py`) automatically spins up the FastAPI daemon in a background thread, simulates SSE streaming calls, checks routing validation, and verifies the `/feedback` ingestion pipeline.

---

## 6. Local Setup and Installation Instructions

To run the full public-health-agent stack locally:

### Prerequisites
- Python 3.11 or 3.12 installed on your machine.
- Astral `uv` tool installed (run `pip install uv` or `uv tool install ...`).
- A Google Cloud Project with Vertex AI / Gemini API enabled, and authenticated local credentials (`gcloud auth application-default login`).

### Step-by-Step Launch
1. **Clone the Repository**:
   ```bash
   git clone https://github.com/Pedrini-29/health-agent-euskadi.git
   cd health-agent-euskadi
   ```

2. **Set up the Python Virtual Environment**:
   Initialize and install dependencies using `uv` (which manages virtual environments dynamically from `pyproject.toml`):
   ```bash
   cd public-health-agent
   uv venv
   uv pip install -e .
   ```

3. **Install ADK Skills (Required)**:
   ```bash
   uv run google-agents-cli setup
   uv run google-agents-cli install
   ```

4. **Launch the FastAPI Agent Server**:
   ```bash
   uv run uvicorn app.fast_api_app:app --host 127.0.0.1 --port 8000
   ```
   *The agent is now serving SSE endpoints on port 8000.*

5. **Launch the Flask Frontend UI**:
   In a separate terminal shell, navigate to the root workspace and run the Flask application:
   ```bash
   # From root workspace directory
   uv pip install flask flask-cors httpx
   python health-ui-app/app.py
   ```
   *The Flask web app will boot up on [http://localhost:5000](http://localhost:5000).*

6. **Access the Application**:
   Open your browser and navigate to [http://localhost:5000](http://localhost:5000). Ensure your browser permits location access, or switch the toggle to **Testing Mode** to mock coordinate feeds.

---

## 7. Cloud Deployment Guide (Google Cloud Run)

To deploy the application to Google Cloud Run as a single consolidated container running both the Flask proxy and the FastAPI ADK agent:

### 1. Enable Required GCP Services
Enable Cloud Build, Artifact Registry, Secret Manager, Cloud Run, and Vertex AI APIs:
```bash
gcloud services enable \
  cloudbuild.googleapis.com \
  run.googleapis.com \
  aiplatform.googleapis.com \
  secretmanager.googleapis.com \
  --project=YOUR_PROJECT_ID
```

### 2. Configure IAM Access (Crucial)
The container's execution identity (typically the default compute engine service account) must be granted `Vertex AI User` permission to allow the ADK workflows to call Gemini models:
```bash
gcloud projects add-iam-policy-binding YOUR_PROJECT_ID \
  --member="serviceAccount:YOUR_COMPUTE_OR_CUSTOM_SA_EMAIL" \
  --role="roles/aiplatform.user"
```

### 3. Build the Container Image
Trigger Google Cloud Build from your local workspace root to build and push the container to your Artifact Registry:
```bash
gcloud builds submit . \
  --tag REGION-docker.pkg.dev/YOUR_PROJECT_ID/YOUR_REPO_NAME/public-health-backend:latest \
  --project YOUR_PROJECT_ID
```

### 4. Deploy to Cloud Run
Deploy the service. Ensure memory is configured to **at least 1Gi** to host both backend tasks, and set **min-instances to 1** to bypass container cold starts in critical triage scenarios:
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

---

## 8. GitHub Pages Setup (Client Frontend Hosting)

The repository is configured with a fully static public frontend client inside the `docs/` directory. This static client is pre-wired to talk directly to your deployed Cloud Run backend, making it suitable for serverless deployment on **GitHub Pages**.

### Step-by-Step Configuration:
1. **Push Changes**: Ensure your changes in the repository are committed and pushed to GitHub.
2. **Access Settings**: Open your repository page on GitHub and click on the **Settings** tab.
3. **Navigate to Pages**: Under the *Code and automation* section in the left sidebar, click on **Pages**.
4. **Build and Deployment Settings**:
   * **Source**: Select **Deploy from a branch** from the dropdown menu.
   * **Branch**: Select your main branch (e.g. `main` or `master`).
   * **Folder**: In the secondary dropdown, change `/ (root)` to **`/docs`**.
5. **Save**: Click **Save**.
6. **Live URL**: GitHub will automatically trigger a GitHub Actions workflow to build and publish the site. Once complete, your live HTTPS address (e.g. `https://<your-username>.github.io/health-agent-euskadi/`) will be displayed at the top of the Pages settings page.

---

## 9. Conclusions & Future Roadmap

Health Agent Euskadi demonstrates the feasibility of combining agentic workflows with regional open data structures. The predictability of the ADK workflow guarantees that life-or-death queries are handled with strict clinical safety standards. 

### Future Work
- **Live Regional API Integrations**: Connect with the Basque Health Service (Osakidetza) APIs to check real-time queue lengths at primary care clinics and ER wait times.
- **Euskara (Basque) Language Support**: Expand the transcription and translation pipelines to natively support the Basque language (Euskara) alongside Spanish and English.
- **Multimodal Symptom Scanning**: Incorporate camera capabilities to allow users to scan wounds or burns directly, passing visual content to the gravity sorting model.
