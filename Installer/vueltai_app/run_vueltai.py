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
