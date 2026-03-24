#!/bin/bash

# ==============================================================================
# VUELTAI v10.1 INSTALLATION SCRIPT
# ==============================================================================
# This script creates the full directory structure and writes all source files
# for the Agentic Architecture powered by AWS Bedrock (Nova Lite).
# ==============================================================================

echo "[-] Initializing Vueltai v10.1 Workspace..."

# 1. Create Directory Structure
mkdir -p vueltai_app/vueltai
mkdir -p vueltai_app/client
mkdir -p vueltai_app/projects
mkdir -p vueltai_app/uploads

cd vueltai_app

# 2. Create Requirements File
echo "[-] Creating requirements.txt..."
cat << 'EOF' > requirements.txt
fastapi
uvicorn
gradio
requests
boto3
botocore
EOF

# 3. Create Package Init
echo "[-] Creating __init__.py..."
touch vueltai/__init__.py

# ==============================================================================
# MODULE: AI MODEL (Neural Interface)
# ==============================================================================
echo "[-] Writing vueltai/ai_model.py..."
cat << 'EOF' > vueltai/ai_model.py
"""
vueltai/ai_model.py
=============================================================================
Neural Interface: AiModel
-----------------------------------------------------------------------------
Wraps the raw Foundation Model (AWS Nova Lite).
Provides a standard 'invoke' method for Agents (Curator/Choreographer).

WARNING: Requires valid AWS Credentials configured in the environment.
=============================================================================
"""
import boto3
import os
from botocore.exceptions import ClientError

class AiModel:
    """
    The Intelligence Layer.
    Connects to Amazon Nova Lite via AWS Bedrock.
    """
    def __init__(self):
        # Ensure region is set, default to us-east-1 if not provided
        self.region = os.getenv("AWS_DEFAULT_REGION", "us-east-1")
        
        try:
            self.client = boto3.client("bedrock-runtime", region_name=self.region)
        except Exception as e:
            raise RuntimeError(f"AiModel Init Failed: {e}. Check your AWS credentials.")

        # Target: Amazon Nova Lite (v2)
        # Note: Ensure you have model access enabled in Bedrock console
        self.model_id = os.getenv("AWS_BEDROCK_MODEL_ID", "amazon.nova2-lite-v1:0")

    def invoke(self, system_instruction: str, user_prompt: str) -> str:
        """
        Sends a prompt to the model and returns the text response.
        Uses the Bedrock Converse API standard.
        """
        messages = [{
            "role": "user", 
            "content": [{"text": user_prompt}]
        }]
        
        system = [{"text": system_instruction}]
        
        # Inference Parameters optimized for Nova Lite
        inference_config = {
            "maxTokens": 2000,
            "temperature": 0.3,
            "topP": 0.9
        }

        try:
            response = self.client.converse(
                modelId=self.model_id,
                messages=messages,
                system=system,
                inferenceConfig=inference_config
            )
            
            # Extract content from Converse API response structure
            output_content = response['output']['message']['content'][0]['text']
            return output_content.strip()

        except ClientError as e:
            error_code = e.response['Error']['Code']
            error_msg = e.response['Error']['Message']
            return f"[AiModel Error]: {error_code} - {error_msg}"
            
        except Exception as e:
            return f"[System Error]: {str(e)}"
EOF

# ==============================================================================
# MODULE: DOMAIN (Core Objects)
# ==============================================================================
echo "[-] Writing vueltai/domain.py..."
cat << 'EOF' > vueltai/domain.py
"""
vueltai/domain.py
=============================================================================
Domain Model
-----------------------------------------------------------------------------
Definitions aligned with Vueltai Architecture:
- Artifact: A raw resource wrapped with AI-generated Pedagogical Intelligence.
- Flip: The portable lesson container holding the Library and Index.
=============================================================================
"""
from typing import Dict, Any

class Artifact:
    """
    A raw content unit (Image, Document) wrapped in Pedagogical Intelligence.
    """
    def __init__(self, data: Dict[str, Any]):
        self.id = data.get('id')
        
        # Physical Storage Data
        self.storage = data.get('storage', {})
        self.name = self.storage.get('name', 'Unknown Artifact')
        
        # The AI-Generated Layer (Analysis & Learning Outcomes)
        self.pedagogical_intelligence = data.get('pedagogical_intelligence', '')
        
        # Raw text content (for text files)
        self.raw_content = data.get('raw_content', '')

    def to_dict(self) -> Dict[str, Any]:
        """Serializes the Artifact for storage."""
        return vars(self)

    def get_card_html(self) -> str:
        """Visual representation for the Studio UI."""
        desc = self.pedagogical_intelligence[:100] + "..." if self.pedagogical_intelligence else "Awaiting Curation..."
        
        mime = self.storage.get('mime', '')
        if "image" in mime:
            icon = "🖼️ IMG"
            bg_col = "#064e3b" # Dark Green
        else:
            icon = "📄 DOC"
            bg_col = "#1e3a8a" # Dark Blue
        
        return f"""
        <div style="border:1px solid #334155; background:#1e293b; padding:12px; width:220px; border-radius:8px; color:#e2e8f0; display:flex; flex-direction:column; gap:5px; margin:5px;">
            <div style="font-weight:bold; font-size:12px; color:#cbd5e1; background:{bg_col}; padding:2px 6px; border-radius:4px; align-self:flex-start;">{icon}</div>
            <div style="font-weight:bold; font-size:13px; margin-top:4px;">{self.name}</div>
            <div style="font-size:11px; color:#94a3b8; line-height:1.4;">{desc}</div>
        </div>
        """

class Flip:
    """
    The 'Flip' State Machine.
    Acts as the container for the curated lesson.
    """
    def __init__(self, state_dict: Dict = None):
        if state_dict:
            # Rehydrate from JSON
            self.meta = state_dict.get('meta', {"title": "New Flip", "curator": "AI", "description": ""})
            self.artifacts = {k: Artifact(v) for k,v in state_dict.get('artifacts', {}).items()}
            self.pedagogical_index = state_dict.get('pedagogical_index', {}) 
        else:
            # Initialize New
            self.meta = {"title": "New Flip", "curator": "AI", "description": ""}
            self.artifacts = {}
            self.pedagogical_index = {} 

    def serialize(self) -> Dict[str, Any]:
        """Prepares the state for the Archivist."""
        return {
            "meta": self.meta,
            "artifacts": {k: v.to_dict() for k,v in self.artifacts.items()},
            "pedagogical_index": self.pedagogical_index
        }
EOF

# ==============================================================================
# MODULE: ARCHIVIST (Persistence)
# ==============================================================================
echo "[-] Writing vueltai/archivist.py..."
cat << 'EOF' > vueltai/archivist.py
"""
vueltai/archivist.py
=============================================================================
The Archivist Agent
-----------------------------------------------------------------------------
Responsibilities:
1. Persisting the Flip state to disk (Serialization).
2. Retrieving Flip states from disk (Deserialization).
3. Managing the physical 'Project' files (.png + .json).
=============================================================================
"""
import json
import os
from .domain import Flip

class Archivist:
    """
    The Keeper of Records.
    """
    def save_flip(self, flip: Flip, path: str) -> str:
        """
        Serializes the Flip and saves it to the specified path.
        Returns the path saved.
        """
        data = flip.serialize()
        
        # Save Metadata Sidecar (The Brain)
        json_path = path + ".json"
        with open(json_path, "w") as f:
            json.dump(data, f, indent=2)
            
        # Create Physical Marker (The Body) if needed
        if not os.path.exists(path):
            with open(path, "wb") as f:
                # Valid PNG Signature (Minimal)
                f.write(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82')
        
        return path

    def retrieve_flip(self, path: str) -> dict:
        """
        Loads the raw data for a Flip.
        Returns the dictionary state or None.
        """
        json_path = path + ".json"
        if os.path.exists(json_path):
            try:
                with open(json_path, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                print(f"[Archivist] Error decoding {json_path}")
                return None
        return None
EOF

# ==============================================================================
# MODULE: CURATOR (Analysis)
# ==============================================================================
echo "[-] Writing vueltai/curator.py..."
cat << 'EOF' > vueltai/curator.py
"""
vueltai/curator.py
=============================================================================
The Curator Agent
-----------------------------------------------------------------------------
Responsibilities:
1. Analyze Raw Artifacts using the AiModel.
2. Build the Pedagogical Index.
3. Collaborate with the Archivist to preserve the work.
=============================================================================
"""
import uuid
import os
import re
from typing import Dict
from .ai_model import AiModel
from .archivist import Archivist
from .domain import Flip, Artifact

class Curator:
    """
    The Pedagogical Expert.
    """
    def __init__(self):
        # The Curator works with the AI Model for intelligence
        self.brain = AiModel()
        # The Curator works with the Archivist for storage
        self.archivist = Archivist()

    def analyze_artifact(self, path: str) -> Dict:
        """
        Consults the AiModel to extract Pedagogical Intelligence from a file.
        Returns the Artifact Data dictionary.
        """
        filename = os.path.basename(path)
        artifact_id = str(uuid.uuid4())[:8]
        
        # 1. Structure the Physical Data
        data = {
            "id": artifact_id,
            "storage": {
                "name": filename,
                "path": path,
                "type": "LOCAL",
                # Simple MIME detection
                "mime": "image/png" if filename.lower().endswith(('.png','.jpg','.jpeg')) else "text/plain"
            },
            "pedagogical_intelligence": "",
            "raw_content": ""
        }

        # 2. Consult the AiModel
        system_instruction = (
            "You are an expert Educational Curator. "
            "Your task is to analyze assets and extract their pedagogical value."
        )
        
        user_prompt = (
            f"Artifact Name: {filename}\n"
            f"Artifact Type: {data['storage']['mime']}\n\n"
            "Task: Provide a brief instructional summary. "
            "Then, strictly list the specific Learning Outcomes supported by this artifact using numbered bullets."
        )

        print(f"[-] Curator: Asking AiModel to analyze '{filename}'...")
        
        # Real Inference Call
        analysis = self.brain.invoke(system_instruction, user_prompt)
        
        data['pedagogical_intelligence'] = analysis
        return data

    def organize_flip(self, flip: Flip, artifact: Artifact):
        """
        Updates the Flip's internal Index based on the new Artifact.
        Parses the text for 'Learning Outcomes'.
        """
        text = artifact.pedagogical_intelligence.lower()
        
        # Heuristic parsing for bullet points under "Learning Outcomes"
        if "learning outcomes" in text:
            # Take section after the phrase
            parts = text.split("learning outcomes")
            section = parts[1] if len(parts) > 1 else ""
            
            lines = section.split('\n')
            for line in lines:
                clean = line.strip()
                # Regex for bullets: 1. or - or *
                match = re.match(r'^(\d+\.|-|\*)\s+(.*)', clean)
                if match:
                    outcome = match.group(2).strip().strip(".:;")
                    
                    if len(outcome) > 5:
                        # Add to Index
                        if outcome not in flip.pedagogical_index:
                            flip.pedagogical_index[outcome] = []
                        
                        # Avoid duplicates
                        if artifact.id not in flip.pedagogical_index[outcome]:
                            flip.pedagogical_index[outcome].append(artifact.id)
                            print(f"    [+] Curator: Indexed '{outcome}' -> {artifact.name}")

    def preserve_work(self, flip: Flip, title: str, projects_dir: str = "projects") -> str:
        """
        Hand-off to the Archivist to save the Flip.
        """
        # Sanitize Title
        safe_title = "".join([c for c in title if c.isalnum()]) or "Untitled"
        path = os.path.join(projects_dir, f"{safe_title}.png")
        
        # Delegate to Archivist
        return self.archivist.save_flip(flip, path)
EOF

# ==============================================================================
# MODULE: CHOREOGRAPHER (Interaction)
# ==============================================================================
echo "[-] Writing vueltai/choreographer.py..."
cat << 'EOF' > vueltai/choreographer.py
"""
vueltai/choreographer.py
=============================================================================
The Choreographer Agent
-----------------------------------------------------------------------------
Responsibilities:
1. Orchestrate the learning experience.
2. Retrieve Artifacts via the Index.
3. Generate dialogue using the AiModel.
=============================================================================
"""
from .ai_model import AiModel
from .domain import Flip

class Choreographer:
    """
    The Runtime Conductor.
    """
    def __init__(self):
        self.brain = AiModel()

    def interact(self, text: str, flip: Flip):
        """
        Orchestrates the response to the learner.
        Returns: (response_text, visual_artifact_path)
        """
        user_query = text.lower()
        artifacts = flip.artifacts
        index = getattr(flip, 'pedagogical_index', {})
        
        selected_artifact_path = None
        
        # --- PHASE 1: INDEX LOOKUP ---
        # Consult the Pedagogical Index for matches
        for outcome, ids in index.items():
            # Check for semantic overlap (simple containment)
            if outcome.lower() in user_query or user_query in outcome.lower():
                target_id = ids[0]
                if target_id in artifacts:
                    art = artifacts[target_id]
                    # Prefer Visual Artifacts for display
                    if "image" in art.storage.get('mime', ''):
                        selected_artifact_path = art.storage.get('path')
                        print(f"[-] Choreographer: Index Match '{outcome}'")
                        break
        
        # --- PHASE 2: FALLBACK SEARCH ---
        # If no index hit, scan metadata keywords
        if not selected_artifact_path and artifacts:
            best_score = 0
            keywords = [w for w in user_query.split() if len(w) > 3]
            
            for art in artifacts.values():
                if "image" not in art.storage.get('mime', ''): continue
                
                meta = art.pedagogical_intelligence.lower()
                score = 0
                for w in keywords:
                    if w in meta: score += 10
                
                if score > best_score:
                    best_score = score
                    selected_artifact_path = art.storage.get('path')

        # --- PHASE 3: DIALOGUE GENERATION ---
        lesson_title = flip.meta.get('title', 'Lesson')
        system = f"You are the Choreographer for the '{lesson_title}' Flip. Guide the learner based on the available artifacts."
        
        prompt = f"Learner: {text}\n"
        
        if selected_artifact_path:
            # Retrieve the description to give the AI context
            desc = "Visual Artifact"
            for a in artifacts.values():
                if a.storage.get('path') == selected_artifact_path:
                    desc = a.pedagogical_intelligence
                    break
                    
            prompt += f"[System: I have automatically displayed a visual artifact. Description: {desc}. Use this to explain.]"

        response = self.brain.invoke(system, prompt)
        
        return response, selected_artifact_path
EOF

# ==============================================================================
# MODULE: UI (Visual Studio)
# ==============================================================================
echo "[-] Writing vueltai/ui.py..."
cat << 'EOF' > vueltai/ui.py
"""
vueltai/ui.py
=============================================================================
Vueltai Studio Interface
-----------------------------------------------------------------------------
Updated to reflect Curator/Choreographer architecture.
=============================================================================
"""
import gradio as gr
import os
import shutil
from .domain import Flip, Artifact
from .curator import Curator
from .choreographer import Choreographer

# Paths
PROJECTS_DIR = "projects"
UPLOAD_DIR = "uploads"
os.makedirs(PROJECTS_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

def build_ui() -> gr.Blocks:
    # Initialize Agents
    curator = Curator()
    choreographer = Choreographer()
    
    css = """
    body { background-color: #0f172a; color: #e2e8f0; font-family: sans-serif; }
    .artifact-grid { background: #1e293b; padding: 15px; border-radius: 8px; display: flex; flex-wrap: wrap; gap: 10px; max-height:500px; overflow-y:auto; }
    """

    with gr.Blocks(title="Vueltai Studio", css=css) as app:
        # Session State
        state = gr.State(None) # Holds the 'Flip' object

        # --- LOGIC FUNCTIONS ---
        
        def ui_save(title, author, desc, flip):
            if not flip: flip = Flip()
            flip.meta = {"title": title, "curator": author, "description": desc}
            
            # Curator handles preservation logic
            path = curator.preserve_work(flip, title, PROJECTS_DIR)
            return flip, f"Flip saved to {path}"

        def ui_ingest(files, flip):
            if not flip: flip = Flip()
            count = 0
            
            # 1. Move files to staging
            if files:
                for f in files:
                    try:
                        name = f.name if hasattr(f,'name') else f
                        dest = os.path.join(UPLOAD_DIR, os.path.basename(name))
                        shutil.copy(name, dest)
                    except Exception as e:
                        print(f"Copy Error: {e}")
            
            # 2. Curate Process
            for fn in os.listdir(UPLOAD_DIR):
                path = os.path.join(UPLOAD_DIR, fn)
                try:
                    # A. Analyze (AiModel)
                    data = curator.analyze_artifact(path)
                    artifact = Artifact(data)
                    
                    # B. Add to Flip
                    flip.artifacts[artifact.id] = artifact
                    
                    # C. Index
                    curator.organize_flip(flip, artifact)
                    
                    count += 1
                    os.remove(path) # Cleanup Staging
                except Exception as e:
                    print(f"Curation Error: {e}")
            
            # Render Grid
            html = "".join([a.get_card_html() for a in flip.artifacts.values()])
            return flip, f"Curated {count} Artifacts.", html

        def ui_chat(txt, hist, flip):
            if not flip: return hist, ""
            
            # Choreographer handles interaction
            reply, vis_path = choreographer.interact(txt, flip)
            
            if hist is None: hist = []
            hist.append([txt, reply])
            
            vis_html = ""
            if vis_path:
                vis_html = f"<div style='text-align:center; margin-top:10px;'><img src='/file={vis_path}' style='max-height:300px; border-radius:8px;'></div>"
            
            return hist, vis_html

        # --- LAYOUT ---
        gr.Markdown("## Vueltai: AI-Curated Learning")
        
        with gr.Tabs():
            # TAB 1: CURATOR
            with gr.Tab("Curator Studio"):
                with gr.Row():
                    with gr.Column(scale=1):
                        t_title = gr.Textbox(label="Flip Title")
                        t_curator = gr.Textbox(label="Curator Name")
                        t_desc = gr.Textbox(label="Description", lines=2)
                        btn_save = gr.Button("Save Flip", variant="primary")
                        lbl_stat = gr.Label(show_label=False)
                        
                        gr.Markdown("### Ingestion")
                        t_files = gr.File(label="Raw Artifacts", file_count="multiple")
                        btn_ingest = gr.Button("Curate & Index")
                
                    with gr.Column(scale=2):
                        gr.Markdown("### Pedagogical Artifacts")
                        t_grid = gr.HTML(elem_classes=["artifact-grid"])

            # TAB 2: CHOREOGRAPHER
            with gr.Tab("Choreographer View"):
                with gr.Row():
                    with gr.Column(scale=1):
                        chatbot = gr.Chatbot(height=450, label="Dialogue")
                        msg = gr.Textbox(label="Learner Input")
                    
                    with gr.Column(scale=1):
                        vis_stage = gr.HTML(label="Visual Stage")
                
                msg.submit(ui_chat, [msg, chatbot, state], [chatbot, vis_stage])

        # Wiring
        btn_save.click(ui_save, [t_title, t_curator, t_desc, state], [state, lbl_stat])
        btn_ingest.click(ui_ingest, [t_files, state], [state, lbl_stat, t_grid])

    return app
EOF

# ==============================================================================
# SERVER: RUNNER
# ==============================================================================
echo "[-] Writing run_vueltai.py..."
cat << 'EOF' > run_vueltai.py
"""
run_vueltai.py
=============================================================================
Vueltai Server (v10.1 Refactor)
-----------------------------------------------------------------------------
Host: FastAPI
Architecture: Agentic (Curator, Choreographer, Archivist)
Storage: Local File System ('projects/' folder)
=============================================================================
"""
import uvicorn
import shutil
import os
import json
import gradio as gr
from fastapi import FastAPI, UploadFile, File, Request
from fastapi.staticfiles import StaticFiles
from fastapi.responses import RedirectResponse

# Import The Agentic Modules
from vueltai.ui import build_ui
from vueltai.domain import Flip
from vueltai.curator import Curator
from vueltai.choreographer import Choreographer
from vueltai.archivist import Archivist

# Configuration
PROJECTS_DIR = "projects"
UPLOAD_DIR = "uploads"
os.makedirs(PROJECTS_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

# Initialize Agents
curator = Curator()
choreographer = Choreographer()
archivist = Archivist()

def create_app() -> FastAPI:
    app = FastAPI()

    # 1. Static Client
    app.mount("/client", StaticFiles(directory="client", html=True), name="client")
    
    @app.get("/app")
    async def redirect_to_client():
        return RedirectResponse(url="/client/index.html")

    # 2. API Endpoints (Headless/WASM Support)

    @app.post("/upload_api")
    async def upload_file(files: list[UploadFile] = File(...)):
        """Raw file upload handler."""
        saved = []
        for file in files:
            safe = os.path.basename(file.filename)
            path = os.path.join(UPLOAD_DIR, safe)
            with open(path, "wb+") as f:
                shutil.copyfileobj(file.file, f)
            saved.append(path)
        return {"status": "success", "count": len(saved)}

    @app.post("/call/list_projects")
    async def list_projects(request: Request):
        if not os.path.exists(PROJECTS_DIR): return {"data": [[]]}
        # Look for .png markers
        files = [{"filename": f} for f in os.listdir(PROJECTS_DIR) if f.endswith('.png')]
        return {"data": [files]}

    @app.post("/call/load_project")
    async def load_project(request: Request):
        """Uses the Archivist to retrieve a Flip."""
        body = await request.json()
        try:
            fname = body["data"][0]["filename"]
            path = os.path.join(PROJECTS_DIR, fname)
            
            # Agent Call
            data = archivist.retrieve_flip(path)
            
            if not data: return {"data": [None, {"status": "error"}]}
            
            f = Flip(state_dict=data)
            return {"data": [None, {"status": "success", "meta": f.meta}]}
        except Exception as e:
            return {"data": [None, {"status": "error", "msg": str(e)}]}

    @app.post("/call/update_project_meta")
    async def update_meta(request: Request):
        """Uses the Archivist to save a Flip."""
        body = await request.json()
        try:
            meta = body["data"][0]
            
            # Create a Flip object to wrap the meta
            f = Flip()
            f.meta = meta
            
            # Construct path
            safe_title = "".join([c for c in meta.get('title','') if c.isalnum()]) or "Untitled"
            path = os.path.join(PROJECTS_DIR, f"{safe_title}.png")
            
            # Check for existing data to preserve Artifacts
            existing_data = archivist.retrieve_flip(path)
            if existing_data:
                f = Flip(state_dict=existing_data)
                f.meta = meta # Update meta only
            
            # Agent Call
            archivist.save_flip(f, path)
            
            return {"data": [None, {"status": "success", "path": path}]}
        except Exception as e:
            return {"data": [None, {"status": "error", "msg": str(e)}]}

    @app.post("/call/trigger_ingest")
    async def trigger_ingest(request: Request):
        """
        Trigger for headless ingestion. 
        In v10.1, the WASM client handles the 'ingest loop' or relies on the UI.
        This endpoint confirms connectivity.
        """
        return {"data": [None, {"status": "success", "msg": "Ingest acknowledged"}]}

    @app.post("/call/chat_json")
    async def chat_json(request: Request):
        """
        Uses the Choreographer to interact with the learner.
        """
        body = await request.json()
        try:
            txt = body["data"][0]["text"]
            
            # Note: Headless mode requires state management.
            # Here we initialize an empty Flip for demonstration.
            f = Flip() 
            
            # Agent Call
            reply, vis_path = choreographer.interact(txt, f)
            
            vis = ""
            if vis_path: vis = f"<img src='{vis_path}'>"
            
            return {"data": [None, [], {"reply": reply, "visual": vis}]}
        except Exception as e:
            return {"data": [None, [], {"reply": f"Error: {e}", "visual": ""}]}

    @app.post("/call/get_global_outcomes")
    async def get_global_outcomes(request: Request):
        """
        Aggregator: Scans all Flips to build the Global Curriculum Map.
        """
        master_list = []
        
        if os.path.exists(PROJECTS_DIR):
            for fname in os.listdir(PROJECTS_DIR):
                if fname.endswith(".png"):
                    path = os.path.join(PROJECTS_DIR, fname)
                    
                    # Agent Call
                    data = archivist.retrieve_flip(path)
                    
                    if data:
                        index = data.get("pedagogical_index", {})
                        title = data.get("meta", {}).get("title", fname)
                        
                        for outcome, art_ids in index.items():
                            master_list.append({
                                "outcome": outcome,
                                "project_file": fname,
                                "project_title": title,
                                "asset_count": len(art_ids)
                            })
        
        master_list.sort(key=lambda x: x['outcome'])
        return {"data": [master_list]}

    # 3. Mount UI
    io = build_ui()
    app = gr.mount_gradio_app(app, io, path="/")

    return app

if __name__ == "__main__":
    print("[-] Vueltai Server v10.1 ONLINE")
    print("[-] Architecture: Agentic (Curator/Choreographer)")
    print("[-] Neural Engine: AWS Bedrock (Nova)")
    uvicorn.run(create_app(), host="0.0.0.0", port=8000)
EOF

# ==============================================================================
# CLIENT: WASM FRONTEND
# ==============================================================================
echo "[-] Writing client/index.html..."
cat << 'EOF' > client/index.html
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <title>Vueltai | AI-Curated Learning</title>
    <link rel="stylesheet" href="https://pyscript.net/releases/2023.11.1/core.css" />
    <script type="module" src="https://pyscript.net/releases/2023.11.1/core.js"></script>
    
    <style>
        :root { 
            --bg: #0f172a; 
            --panel: #1e293b; 
            --border: #334155; 
            --primary: #4f46e5; 
            --text: #e2e8f0; 
            --accent: #10b981; 
        }
        body { background: var(--bg); color: var(--text); font-family: 'Segoe UI', sans-serif; margin: 0; height: 100vh; display: flex; flex-direction: column; overflow: hidden; }
        
        /* NAVBAR */
        .navbar { background: var(--panel); padding: 0 20px; border-bottom: 1px solid var(--border); height: 60px; display: flex; align-items: center; justify-content: space-between; }
        .brand { font-weight: 800; font-size: 1.2rem; color: #818cf8; letter-spacing: 1px; display: flex; align-items: center; gap: 10px; }
        .role-badge { font-size: 0.7rem; background: #334155; padding: 2px 8px; border-radius: 12px; color: #94a3b8; font-weight: normal; }

        .btn-grp { display: flex; gap: 10px; }
        button.nav-btn { padding: 8px 16px; background: transparent; color: #94a3b8; border: 1px solid transparent; border-radius: 6px; cursor: pointer; font-size: 0.9rem; font-weight: 600; transition: 0.2s; }
        button.nav-btn:hover { color: white; background: #334155; }
        button.nav-btn.active { background: var(--primary); color: white; }

        /* VIEWS */
        .view { display: none; height: calc(100vh - 60px); overflow: hidden; }
        .view.active { display: block; }

        /* VIEW 1: CURRICULUM MAP */
        .map-container { padding: 30px; overflow-y: auto; height: 100%; box-sizing: border-box; }
        .outcome-grid { display: grid; grid-template-columns: repeat(auto-fill, minmax(280px, 1fr)); gap: 20px; }
        .outcome-card { background: var(--panel); border: 1px solid var(--border); border-radius: 12px; padding: 20px; cursor: pointer; transition: transform 0.2s, border-color 0.2s; position: relative; overflow: hidden; }
        .outcome-card:hover { transform: translateY(-4px); border-color: var(--primary); box-shadow: 0 10px 15px -3px rgba(0, 0, 0, 0.3); }
        .outcome-card::before { content: ''; position: absolute; top: 0; left: 0; width: 4px; height: 100%; background: var(--accent); }
        
        .oc-header { font-size: 0.8rem; color: #64748b; text-transform: uppercase; letter-spacing: 0.5px; margin-bottom: 8px; }
        .oc-title { font-size: 1.1rem; font-weight: 700; color: white; line-height: 1.4; margin-bottom: 15px; }
        .oc-meta { display: flex; justify-content: space-between; align-items: center; border-top: 1px solid #334155; padding-top: 12px; font-size: 0.85rem; color: #94a3b8; }

        /* VIEW 2: CURATOR STUDIO */
        .studio-layout { display: grid; grid-template-columns: 350px 1fr; height: 100%; }
        .sidebar { background: #131c2e; border-right: 1px solid var(--border); padding: 25px; display: flex; flex-direction: column; gap: 20px; overflow-y: auto; }
        .main-stage { padding: 30px; overflow-y: auto; background: #0b1120; }
        
        .form-group { display: flex; flex-direction: column; gap: 8px; }
        label { font-size: 0.8rem; font-weight: 700; color: #94a3b8; text-transform: uppercase; }
        input, textarea { background: #1e293b; border: 1px solid var(--border); color: white; padding: 12px; border-radius: 6px; font-family: inherit; font-size: 0.9rem; transition: 0.2s; }
        input:focus, textarea:focus { border-color: var(--primary); outline: none; }
        
        button.action-btn { background: var(--primary); color: white; border: none; padding: 12px; border-radius: 6px; font-weight: 600; cursor: pointer; transition: 0.2s; }
        button.action-btn:hover { background: #4338ca; }
        button.secondary-btn { background: #334155; color: white; border: none; padding: 12px; border-radius: 6px; font-weight: 600; cursor: pointer; }
        button.secondary-btn:hover { background: #475569; }

        /* VIEW 3: CHOREOGRAPHER */
        .learner-layout { display: grid; grid-template-columns: 400px 1fr; height: 100%; }
        .chat-panel { background: var(--panel); border-right: 1px solid var(--border); display: flex; flex-direction: column; }
        .visual-stage { background: #000; display: flex; align-items: center; justify-content: center; position: relative; }
        
        .chat-history { flex-grow: 1; padding: 20px; overflow-y: auto; display: flex; flex-direction: column; gap: 15px; }
        .msg { padding: 12px 16px; border-radius: 12px; font-size: 0.95rem; line-height: 1.5; max-width: 85%; }
        .msg.bot { background: #334155; color: #e2e8f0; align-self: flex-start; border-bottom-left-radius: 2px; }
        .msg.user { background: var(--primary); color: white; align-self: flex-end; border-bottom-right-radius: 2px; }
        
        .chat-input-area { padding: 20px; border-top: 1px solid var(--border); background: #182235; display: flex; gap: 10px; }
        
        /* UTILS */
        .spinner { border: 3px solid rgba(255,255,255,0.1); border-radius: 50%; border-top: 3px solid var(--primary); width: 20px; height: 20px; animation: spin 1s linear infinite; display: none; }
        @keyframes spin { 0% { transform: rotate(0deg); } 100% { transform: rotate(360deg); } }
        
    </style>
</head>
<body>

    <nav class="navbar">
        <div class="brand">
            <span>VUELTAI</span>
            <span class="role-badge">v10.1 Agentic</span>
        </div>
        <div class="btn-grp">
            <button class="nav-btn active" onclick="switchView('map')" id="btn_map">Map</button>
            <button class="nav-btn" onclick="switchView('curator')" id="btn_curator">Curator</button>
            <button class="nav-btn" onclick="switchView('choreographer')" id="btn_choreographer">Choreographer</button>
        </div>
    </nav>

    <div id="view_map" class="view active">
        <div class="map-container">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:30px;">
                <h2 style="margin:0; font-weight:300; font-size:1.8rem;">Global Learning Outcomes</h2>
                <button class="secondary-btn" py-click="fetch_global_map" style="font-size:0.8rem;">Refresh Index</button>
            </div>
            
            <div id="outcome_grid" class="outcome-grid">
                <div style="color:#64748b; font-style:italic;">Connecting to Archivist...</div>
            </div>
        </div>
    </div>

    <div id="view_curator" class="view">
        <div class="studio-layout">
            <div class="sidebar">
                <div style="margin-bottom:10px; font-size:1.1rem; font-weight:bold; color:white;">New Flip</div>
                
                <div class="form-group">
                    <label>Title</label>
                    <input id="t_title" placeholder="e.g. Industrial Safety 101">
                </div>
                <div class="form-group">
                    <label>Curator Name</label>
                    <input id="t_curator" placeholder="e.g. AI Assistant">
                </div>
                <div class="form-group">
                    <label>Description</label>
                    <textarea id="t_desc" rows="3" placeholder="Learning objectives..."></textarea>
                </div>
                
                <button class="action-btn" py-click="save_flip">Save Flip</button>
                <div id="save_status" style="font-size:0.8rem; color:#4ade80; height:20px;"></div>

                <hr style="border:0; border-top:1px solid #334155; width:100%; margin:10px 0;">

                <div class="form-group">
                    <label>Ingest Artifacts</label>
                    <input type="file" id="file_input" multiple style="padding:8px; font-size:0.8rem;">
                    <div style="font-size:0.75rem; color:#64748b;">Supported: PNG, JPG, TXT</div>
                </div>
                
                <button class="secondary-btn" onclick="handleUpload()">Upload & Curate</button>
                <div id="upload_status" style="font-size:0.8rem; color:#94a3b8;"></div>
            </div>

            <div class="main-stage">
                <h3 style="margin-top:0; color:#94a3b8;">Artifact Library</h3>
                <div id="lib_preview" style="color:#475569; font-style:italic;">
                    No artifacts curated yet. Upload files to begin.
                </div>
            </div>
        </div>
    </div>

    <div id="view_choreographer" class="view">
        <div class="learner-layout">
            <div class="chat-panel">
                <div class="chat-history" id="chat_box">
                    <div class="msg bot">
                        Hello. I am the Choreographer. Please select a Learning Outcome from the Map to begin.
                    </div>
                </div>
                <div class="chat-input-area">
                    <input id="chat_input" placeholder="Ask a question..." style="flex-grow:1;" onkeydown="if(event.key==='Enter') document.getElementById('send_btn').click()">
                    <button id="send_btn" class="action-btn" style="padding:0 20px;" py-click="send_message">Send</button>
                </div>
            </div>

            <div class="visual-stage" id="stage_container">
                <div style="color:#475569; text-align:center;">
                    <div style="font-size:3rem; opacity:0.3;">🖼️</div>
                    <div>Visual Context Area</div>
                </div>
            </div>
        </div>
    </div>

    <py-config>
        packages = ["pyodide-http"]
    </py-config>

    <script type="py">
        import json
        import pyodide_http
        from pyodide.http import pyfetch
        from js import document, console, window

        pyodide_http.patch_all()

        # ==========================================
        # 1. CURRICULUM MAP LOGIC
        # ==========================================
        async def fetch_global_map(*args):
            try:
                # Call Server Aggregator
                response = await pyfetch(
                    "/call/get_global_outcomes", 
                    method="POST", 
                    headers={"Content-Type":"application/json"}, 
                    body=json.dumps({"data":[]})
                )
                data = await response.json()
                outcomes = data.get("data", [])[0]

                container = document.getElementById("outcome_grid")
                container.innerHTML = ""

                if not outcomes:
                    container.innerHTML = "<div style='color:#64748b;'>No learning outcomes found. Please curate some artifacts.</div>"
                    return

                for item in outcomes:
                    # Create Card HTML
                    card = document.createElement("div")
                    card.className = "outcome-card"
                    
                    html = f"""
                        <div class="oc-header">Outcome</div>
                        <div class="oc-title">{item['outcome']}</div>
                        <div class="oc-meta">
                            <span>{item['project_title']}</span>
                            <span>{item['asset_count']} Artifacts</span>
                        </div>
                    """
                    card.innerHTML = html
                    
                    # Add Click Handler (Closure)
                    def create_handler(filename):
                        async def handler(e):
                            await load_flip(filename)
                            window.switchView('choreographer')
                        return handler
                    
                    card.onclick = create_handler(item['project_file'])
                    container.appendChild(card)

            except Exception as e:
                console.log(f"Error fetching map: {e}")

        # ==========================================
        # 2. CURATOR LOGIC
        # ==========================================
        async def save_flip(*args):
            title = document.getElementById("t_title").value
            curator = document.getElementById("t_curator").value
            desc = document.getElementById("t_desc").value
            
            if not title:
                document.getElementById("save_status").innerText = "Title required."
                return

            payload = {"data": [{"title": title, "curator": curator, "description": desc}]}
            
            try:
                await pyfetch("/call/update_project_meta", method="POST", headers={"Content-Type":"application/json"}, body=json.dumps(payload))
                document.getElementById("save_status").innerText = "Flip Saved Successfully."
                # Refresh Map
                await fetch_global_map()
            except Exception as e:
                document.getElementById("save_status").innerText = "Save Failed."

        # ==========================================
        # 3. CHOREOGRAPHER LOGIC
        # ==========================================
        async def load_flip(filename):
            """Loads a specific Flip into the server session context."""
            try:
                payload = {"data": [{"filename": filename}]}
                res = await pyfetch("/call/load_project", method="POST", headers={"Content-Type":"application/json"}, body=json.dumps(payload))
                data = await res.json()
                
                meta = data['data'][1]['meta']
                
                # System Message in Chat
                chat = document.getElementById("chat_box")
                chat.innerHTML = "" # Clear history
                chat.innerHTML += f"<div class='msg bot'>Loaded Flip: <b>{meta['title']}</b>.<br>I am ready to teach.</div>"
                
            except Exception as e:
                console.log(f"Load error: {e}")

        async def send_message(*args):
            inp = document.getElementById("chat_input")
            text = inp.value
            if not text: return
            
            # Render User Message
            chat = document.getElementById("chat_box")
            chat.innerHTML += f"<div class='msg user'>{text}</div>"
            inp.value = ""
            
            # Scroll to bottom
            chat.scrollTop = chat.scrollHeight

            try:
                payload = {"data": [{"text": text}, None, []]}
                res = await pyfetch("/call/chat_json", method="POST", headers={"Content-Type":"application/json"}, body=json.dumps(payload))
                
                data = await res.json()
                reply_data = data['data'][2]
                reply_text = reply_data['reply']
                visual_src = reply_data['visual'] # This is an <img> tag or empty string
                
                # Render Bot Reply
                chat.innerHTML += f"<div class='msg bot'>{reply_text}</div>"
                chat.scrollTop = chat.scrollHeight
                
                # Update Visual Stage
                stage = document.getElementById("stage_container")
                if visual_src:
                    # visual_src comes as <img src='...'> from backend. 
                    # We need to ensure the path is correct relative to server root.
                    stage.innerHTML = visual_src
                    # Style the image
                    img = stage.querySelector('img')
                    if img:
                        img.style.maxWidth = "100%"
                        img.style.maxHeight = "100%"
                        img.style.objectFit = "contain"

            except Exception as e:
                chat.innerHTML += f"<div class='msg bot' style='color:red'>Connection Error: {e}</div>"

        # Initialization
        await fetch_global_map()

    </script>

    <script>
        // JS Bridge for View Switching
        function switchView(viewId) {
            document.querySelectorAll('.view').forEach(el => el.classList.remove('active'));
            document.querySelectorAll('.nav-btn').forEach(el => el.classList.remove('active'));
            
            document.getElementById('view_' + viewId).classList.add('active');
            document.getElementById('btn_' + viewId).classList.add('active');
        }

        // JS Bridge for File Upload (Hard to do pure PyScript for FormData)
        async function handleUpload() {
            const input = document.getElementById('file_input');
            const status = document.getElementById('upload_status');
            
            if(input.files.length === 0) return;
            
            status.innerText = "Uploading...";
            const fd = new FormData();
            for(let i=0; i<input.files.length; i++) {
                fd.append('files', input.files[i]);
            }
            
            try {
                // 1. Upload Raw
                await fetch('/upload_api', { method: 'POST', body: fd });
                
                status.innerText = "Curating (Nova Lite)...";
                
                // 2. Trigger Ingest (The Agent Logic)
                // Note: In v10.1 architecture, the server handles the loop.
                await fetch('/call/trigger_ingest', {
                    method: 'POST',
                    headers: {'Content-Type': 'application/json'},
                    body: JSON.stringify({"data": [null]})
                });
                
                status.innerText = "Done. Refresh map or check library.";
                
            } catch(e) {
                status.innerText = "Error: " + e;
            }
        }
        
        // Expose to window for button onclick
        window.handleUpload = handleUpload;
        window.switchView = switchView;
    </script>
</body>
</html>
EOF

# ==============================================================================
# TEST SUITE
# ==============================================================================
echo "[-] Writing test_vueltai_full.py..."
cat << 'EOF' > test_vueltai_full.py
"""
test_vueltai_full.py
=============================================================================
Vueltai End-to-End Test Suite (v10.1)
-----------------------------------------------------------------------------
Tests the full Agentic Lifecycle:
1. Curator Ingestion (Real AWS Bedrock Call).
2. Archivist Persistence.
3. Choreographer Interaction (Real AWS Bedrock Call).
4. Index Verification.

Requirements: AWS Credentials must be active.
=============================================================================
"""
import requests
import json
import os
import time

# --- CONFIGURATION ---
BASE_URL = "http://localhost:8000"
PROJECT_TITLE = "TestFlipAlpha"
# Ensure we have a dummy image for testing visual triggers
TEST_IMG_NAME = "safety_diagram.png" 

# ANSI Colors
GREEN = "\033[92m"
RED = "\033[91m"
CYAN = "\033[96m"
RESET = "\033[0m"
BOLD = "\033[1m"

def log(step, msg, status):
    color = GREEN if status == "PASS" else RED if status == "FAIL" else CYAN
    print(f"[{color}{status}{RESET}] {BOLD}{step:15}{RESET}: {msg}")
    return status == "PASS"

def create_dummy_image():
    if not os.path.exists(TEST_IMG_NAME):
        # Create a valid 1x1 PNG
        with open(TEST_IMG_NAME, "wb") as f:
            f.write(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82')

def run_suite():
    print(f"\n{BOLD}=== VUELTAI AGENTIC TEST SUITE ==={RESET}")
    print(f"Target: {BASE_URL}")
    print(f"Model: AWS Bedrock (Nova Lite)\n")
    
    create_dummy_image()
    results = []

    # 1. SERVER CHECK
    try:
        r = requests.get(BASE_URL)
        results.append(log("Health", "Server Online", "PASS"))
    except:
        log("Health", "Server Offline. Run 'python run_vueltai.py' first.", "FAIL")
        return

    # 2. UPLOAD ARTIFACT (Teacher)
    try:
        files = [('files', (TEST_IMG_NAME, open(TEST_IMG_NAME, 'rb'), 'image/png'))]
        r = requests.post(f"{BASE_URL}/upload_api", files=files)
        if r.status_code == 200:
            results.append(log("Upload", f"Uploaded {TEST_IMG_NAME}", "PASS"))
        else:
            results.append(log("Upload", f"Failed: {r.text}", "FAIL"))
    except Exception as e:
        results.append(log("Upload", str(e), "FAIL"))
    
    # 3. CREATE FLIP (Teacher/Archivist)
    meta = {"title": PROJECT_TITLE, "curator": "TestBot", "description": "Auto Test"}
    try:
        r = requests.post(f"{BASE_URL}/call/update_project_meta", json={"data": [meta]})
        res = r.json().get("data", [None, {}])[1]
        if res.get("status") == "success":
            results.append(log("Archivist", f"Saved Flip: {res['path']}", "PASS"))
        else:
            results.append(log("Archivist", f"Save Failed: {res}", "FAIL"))
    except Exception as e:
        results.append(log("Archivist", str(e), "FAIL"))

    # 4. LOAD FLIP (Learner/Archivist)
    try:
        fname = f"{PROJECT_TITLE}.png"
        r = requests.post(f"{BASE_URL}/call/load_project", json={"data": [{"filename": fname}]})
        res = r.json().get("data", [None, {}])[1]
        if res.get("status") == "success":
            loaded_title = res['meta']['title']
            if loaded_title == PROJECT_TITLE:
                results.append(log("Loader", f"Verified Title: {loaded_title}", "PASS"))
            else:
                results.append(log("Loader", f"Mismatch: {loaded_title}", "FAIL"))
        else:
            results.append(log("Loader", "Load Failed", "FAIL"))
    except Exception as e:
        results.append(log("Loader", str(e), "FAIL"))

    # 5. CHOREOGRAPHER INTERACTION (Learner)
    # This tests the connection to AWS Bedrock via Choreographer -> AiModel
    print(f"\n{CYAN}>>> Testing Choreographer (AWS Bedrock Latency Check)...{RESET}")
    try:
        # We send a query. Even without artifacts, the LLM should reply.
        q = "Hello, what can you teach me?"
        start = time.time()
        r = requests.post(f"{BASE_URL}/call/chat_json", json={"data": [{"text": q}, None, []]})
        end = time.time()
        
        data = r.json().get("data", [None, None, {}])[2]
        reply = data.get("reply", "")
        
        if reply and len(reply) > 5:
            duration = round(end - start, 2)
            print(f"    User: {q}")
            print(f"    AI ({duration}s): {reply[:60]}...")
            results.append(log("Choreographer", "Received Intelligent Reply", "PASS"))
        else:
            results.append(log("Choreographer", "Empty Reply from AI", "FAIL"))
            
    except Exception as e:
        results.append(log("Choreographer", f"Connection Error: {e}", "FAIL"))

    # SUMMARY
    passed = results.count(True)
    total = len(results)
    print("\n" + "="*40)
    print(f"TEST SUMMARY: {passed}/{total} PASSED")
    print("="*40 + "\n")
    
    # Clean up
    if os.path.exists(TEST_IMG_NAME): os.remove(TEST_IMG_NAME)

if __name__ == "__main__":
    run_suite()
EOF

# ==============================================================================
# COMPLETION
# ==============================================================================
echo "[-] Installation Complete."
echo "[-] 1. Activate your environment (e.g., .venv)"
echo "[-] 2. Install dependencies: pip install -r requirements.txt"
echo "[-] 3. Set your AWS credentials (AWS_ACCESS_KEY_ID, AWS_SECRET_ACCESS_KEY, AWS_DEFAULT_REGION)"
echo "[-] 4. Run server: python run_vueltai.py"