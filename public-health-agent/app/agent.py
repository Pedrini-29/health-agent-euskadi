# ruff: noqa: E402
# Copyright 2026 Google LLC
#
# Licensed under the Apache License, Version 2.0 (the "License");
# you may not use this file except in compliance with the License.
# You may obtain a copy of the License at
#
#     https://www.apache.org/licenses/LICENSE-2.0
#
# Unless required by applicable law or agreed to in writing, software
# distributed under the License is distributed on an "AS IS" BASIS,
# WITHOUT WARRANTIES OR CONDITIONS OF ANY KIND, either express or implied.
# See the License for the specific language governing permissions and
# limitations under the License.

import os
import google.auth
from pydantic import BaseModel, Field
from typing import Literal, List, Dict, Any

from google.adk.agents import LlmAgent
from google.adk.workflow import Workflow, START, node, FunctionNode
from google.adk.events.event import Event
from google.adk.apps import App
from google.adk.models import Gemini
from google.adk.tools import ToolContext
from google.genai import types

# Setup project and location settings
_, project_id = google.auth.default()
os.environ["GOOGLE_CLOUD_PROJECT"] = project_id
os.environ["GOOGLE_CLOUD_LOCATION"] = "global"
os.environ["GOOGLE_GENAI_USE_VERTEXAI"] = "True"

# Import closest locating functions directly from the customization skills folders
import sys
_base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_skills_dir = os.path.join(_base_dir, ".agents", "skills")

sys.path.append(os.path.join(_skills_dir, "retrieving_defibrillators", "scripts"))
sys.path.append(os.path.join(_skills_dir, "retrieving_er_clinics", "scripts"))
sys.path.append(os.path.join(_skills_dir, "retrieving_health_centers", "scripts"))
sys.path.append(os.path.join(_skills_dir, "retrieving_pharmacies", "scripts"))

from filter_defibrillators import get_closest_defibrillators
from filter_pac import get_closest_pac
from filter_health_centers import get_closest_health_centers
from filter_pharmacies import get_closest_pharmacies_and_dispensaries

# --- 1. Define Input and Output Schemas ---

class WorkflowInput(BaseModel):
    message: str = Field(description="The user's health scenario or query.")
    latitude: float = Field(description="User's latitude in decimal degrees.")
    longitude: float = Field(description="User's longitude in decimal degrees.")

class Classification(BaseModel):
    criteria: int = Field(
        description="Gravity classification criteria from 1 to 5. 1: life or death situation, 2: major non-life threatening, 3: minor health issue, 4: trivial request, 5: message not related to healthcare."
    )
    reason: str = Field(description="The justification or reasoning for this classification.")


# --- 2. Define Customizations Skills as Tools ---

def retrieving_defibrillators(tool_context: ToolContext) -> dict:
    """Uses the retrieving-defibrillators skill to find the closest defibrillators (AED/DAE) based on the coordinates.

    Returns:
        dict: Closest defibrillator details including name, distance, coordinates, and Google Maps directions link.
    """
    lat = tool_context.state.get("latitude")
    lon = tool_context.state.get("longitude")
    if lat is None or lon is None:
        return {"error": "User location coordinates not found in session state."}
    try:
        results = get_closest_defibrillators(float(lat), float(lon), limit=1)
        if results:
            closest = results[0]
            dest_lat = closest.get("Latitude_DD")
            dest_lon = closest.get("Longitude_DD")
            directions_url = f"https://www.google.com/maps/dir/?api=1&origin={lat},{lon}&destination={dest_lat},{dest_lon}&travelmode=driving"
            closest["directions_url"] = directions_url
            return {"closest_defibrillator": closest}
        return {"error": "No defibrillators found."}
    except Exception as e:
        return {"error": str(e)}

def retrieving_er_clinics(tool_context: ToolContext) -> dict:
    """Uses the retrieving-er-clinics skill to find the closest ER clinics (PAC) based on the coordinates.

    Returns:
        dict: Closest ER clinic details including name, distance, coordinates, and Google Maps directions link.
    """
    lat = tool_context.state.get("latitude")
    lon = tool_context.state.get("longitude")
    if lat is None or lon is None:
        return {"error": "User location coordinates not found in session state."}
    try:
        results = get_closest_pac(float(lat), float(lon), limit=1)
        if results:
            closest = results[0]
            dest_lat = closest.get("LATWGS84")
            dest_lon = closest.get("LONWGS84")
            directions_url = f"https://www.google.com/maps/dir/?api=1&origin={lat},{lon}&destination={dest_lat},{dest_lon}&travelmode=driving"
            closest["directions_url"] = directions_url
            return {"closest_er_clinic": closest}
        return {"error": "No ER clinics found."}
    except Exception as e:
        return {"error": str(e)}

def retrieving_health_centers(tool_context: ToolContext) -> dict:
    """Uses the retrieving-health-centers skill to find the closest primary health centers based on the coordinates.

    Returns:
        dict: Closest health center details including name, distance, coordinates, and Google Maps directions link.
    """
    lat = tool_context.state.get("latitude")
    lon = tool_context.state.get("longitude")
    if lat is None or lon is None:
        return {"error": "User location coordinates not found in session state."}
    try:
        results = get_closest_health_centers(float(lat), float(lon), limit=1)
        if results:
            closest = results[0]
            dest_lat = closest.get("LATWGS84")
            dest_lon = closest.get("LONWGS84")
            directions_url = f"https://www.google.com/maps/dir/?api=1&origin={lat},{lon}&destination={dest_lat},{dest_lon}&travelmode=driving"
            closest["directions_url"] = directions_url
            return {"closest_health_center": closest}
        return {"error": "No health centers found."}
    except Exception as e:
        return {"error": str(e)}

def retrieving_pharmacies(tool_context: ToolContext) -> dict:
    """Uses the retrieving-pharmacies skill to find the closest pharmacies/dispensaries based on the coordinates.

    Returns:
        dict: Closest pharmacy details including name, distance, coordinates, phone, and Google Maps directions link.
    """
    lat = tool_context.state.get("latitude")
    lon = tool_context.state.get("longitude")
    if lat is None or lon is None:
        return {"error": "User location coordinates not found in session state."}
    try:
        results = get_closest_pharmacies_and_dispensaries(float(lat), float(lon), limit=1)
        if results:
            closest = results[0]
            dest_lat = closest.get("Latitude_DD")
            dest_lon = closest.get("Longitude_DD")
            directions_url = f"https://www.google.com/maps/dir/?api=1&origin={lat},{lon}&destination={dest_lat},{dest_lon}&travelmode=driving"
            closest["directions_url"] = directions_url
            return {"closest_pharmacy": closest}
        return {"error": "No pharmacies found."}
    except Exception as e:
        return {"error": str(e)}



# --- 3. Define Workflow Nodes ---

def init_state(node_input: WorkflowInput) -> Event:
    """Initializes the workflow state with user coordinates and message."""
    return Event(
        output=node_input.message,
        state={
            "latitude": node_input.latitude,
            "longitude": node_input.longitude,
            "user_message": node_input.message
        }
    )

# The Sorting Agent classifies the request
sorting_agent = LlmAgent(
    name="sorting_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction="""Classify the incoming message into one of the following gravity criteria from 1 to 5:
1: Life or death situation (e.g. drowning, big shock at the head, unconscious person, severe bleeding, cardiac arrest)
2: Major non-life threatening health issue (e.g. supposed fracture, second or third degree burn, deep cuts)
3: Minor health issue (small wound, first degree burn, mild sprain)
4: Trivial requests about healthcare (where should I find this medicine, how can I deal with a skin rash, health questions)
5: Message not related to healthcare (e.g. greetings, weather, trivia, off-topic requests)

Evaluate the message carefully and return the numeric criteria and your reasoning.""",
    output_schema=Classification,
    output_key="classification"
)

def route_classification(node_input: dict) -> Event:
    """Routes the workflow based on the classification criteria (1-4 -> response, 5 -> end)."""
    criteria = node_input.get("criteria", 5)
    if criteria == 5:
        return Event(output=node_input, route="unrelated")
    return Event(output=node_input, route="healthcare")

def unrelated_handler(node_input: dict):
    """Handles off-topic/unrelated requests by informing the user and closing the conversation."""
    response_text = "This question is not related to the purpose of the agent."
    yield Event(
        content=types.Content(
            role="model",
            parts=[types.Part.from_text(text=response_text)]
        )
    )
    yield Event(output=response_text)


def load_skill_instruction(skill_name: str) -> str:
    """Reads the SKILL.md file for a given skill and returns its instructions, stripping YAML frontmatter."""
    skill_file_path = os.path.join(_skills_dir, skill_name, "SKILL.md")
    if not os.path.exists(skill_file_path):
        return ""
    with open(skill_file_path, "r", encoding="utf-8") as f:
        content = f.read()
    if content.startswith("---"):
        parts = content.split("---", 2)
        if len(parts) >= 3:
            content = parts[2]
    return content.strip()

defibrillators_skill_instruction = load_skill_instruction("retrieving_defibrillators")
er_clinics_skill_instruction = load_skill_instruction("retrieving_er_clinics")
health_centers_skill_instruction = load_skill_instruction("retrieving_health_centers")
pharmacies_skill_instruction = load_skill_instruction("retrieving_pharmacies")

# The Response Agent performs actions based on criteria and coordinates
response_agent = LlmAgent(
    name="response_agent",
    model=Gemini(
        model="gemini-flash-latest",
        retry_options=types.HttpRetryOptions(attempts=3),
    ),
    instruction=f"""You are a public health response agent. You are assisting a user in a health scenario.
User current coordinates: Latitude {{latitude}}, Longitude {{longitude}}.
User request: "{{user_message}}"
Classification: {{classification[reason]}}
Gravity level — map the criteria number {{classification[criteria]}} to the following label (NEVER write the number in the response):
  1 → LIFE-THREATENING EMERGENCY
  2 → MAJOR NON-LIFE-THREATENING EMERGENCY
  3 → MINOR HEALTH ISSUE
  4 → GENERAL HEALTH QUERY

Depending on the Criteria number, use the appropriate skill instructions:

=== Criteria 1 — Emergency / AED Skill ===
{defibrillators_skill_instruction}

=== Criteria 2 — ER Clinics Skill ===
{er_clinics_skill_instruction}

=== Criteria 3 — Health Centers Skill ===
{health_centers_skill_instruction}

=== Criteria 4 — Pharmacies Skill ===
{pharmacies_skill_instruction}

## Response Structure (MANDATORY — follow this exact order):

### SECTION 1 — IMMEDIATE ACTION (always first)
Start with a short, bold header using the gravity label (e.g. ## ⚠️ LIFE-THREATENING EMERGENCY).
Then immediately write the single most critical action the user must take RIGHT NOW, using bold formatting for key instructions (e.g., **Call 112 immediately**).
Be direct. No pleasantries.

### SECTION 2 — NEAREST RESOURCE (always second)
Use the appropriate skill tool to retrieve the nearest resource.
Output this section using EXACTLY this structure (copy it precisely):

## 📍 Nearest [Resource Type]
**[Name of the location]** — **[distance]** away

[Directions to [Name]]([URL])

(The directions link line must be alone, with a blank line before and after it.)

### SECTION 3 — ADDITIONAL GUIDANCE (always last)
Provide step-by-step first aid or guidance steps formatted as **bullet points** (using - or *).
**Bold the important instructions and verbs** within each bullet point (e.g., "- **Check responsiveness** by tapping the shoulders"). Keep them brief and actionable.

## Formatting Rules (CRITICAL):
1. NEVER mention the criteria number (1/2/3/4/5) in the response — use only the gravity label.
2. Always use the section order above: Immediate Action → Nearest Resource → Additional Guidance.
3. The directions link MUST be on its own line with a blank line above and below it.
4. Format the link EXACTLY as: [Directions to <Name>](<URL>) with NO space between ] and (.
5. Do NOT output raw URLs — always use the markdown link syntax.
6. Keep the response concise and scannable. Use short sentences, **bullet points**, and **bold formatting** for key instructions.
""",
    tools=[
        retrieving_defibrillators,
        retrieving_er_clinics,
        retrieving_health_centers,
        retrieving_pharmacies
    ]
)


# --- 4. Build and Expose the Workflow ---

root_agent = Workflow(
    name="public_health_workflow",
    input_schema=WorkflowInput,
    edges=[
        ('START', init_state),
        (init_state, sorting_agent),
        (sorting_agent, route_classification),
        (route_classification, {
            "unrelated": unrelated_handler,
            "healthcare": response_agent
        })
    ]
)

app = App(
    root_agent=root_agent,
    name="app",
)
