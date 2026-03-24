"""
run_vueltai.py
=============================================================================
Vueltai Server (v11.1 Context Aware)
-----------------------------------------------------------------------------
Fixes:
1. Implements Global Session State (ACTIVE_FLIP).
2. 'load_project' sets the active context.
3. 'chat_json' uses the active context (Fixes "New Flip" / Missing Visuals).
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
from vueltai.domain import Flip, Artifact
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

# --- GLOBAL SESSION STATE ---
# In a multi-user production app, this would be a Redis Store or Session dict.
# For this single-user demo, a global variable is the correct architectural choice.
ACTIVE_FLIP = None

def create_app() -> FastAPI:
    app = FastAPI()
    app.mount("/client", StaticFiles(directory="client", html=True), name="client")
    
    @app.get("/app")
    async def redirect_to_client():
        return RedirectResponse(url="/client/index.html")

    # --- API ENDPOINTS ---

    @app.post("/upload_api")
    async def upload_file(files: list[UploadFile] = File(...)):
        saved = []
        for file in files:
            safe = os.path.basename(file.filename)
            path = os.path.join(UPLOAD_DIR, safe)
            with open(path, "wb+") as f:
                shutil.copyfileobj(file.file, f)
            saved.append(path)
        return {"status": "success", "count": len(saved)}

    @app.post("/call/update_project_meta")
    async def update_meta(request: Request):
        global ACTIVE_FLIP
        body = await request.json()
        try:
            meta = body["data"][0]
            f = Flip()
            f.meta = meta
            
            safe_title = "".join([c for c in meta.get('title','') if c.isalnum()]) or "Untitled"
            path = os.path.join(PROJECTS_DIR, f"{safe_title}.png")
            
            # Preserve artifacts if updating existing
            existing = archivist.retrieve_flip(path)
            if existing:
                f = Flip(state_dict=existing)
                f.meta = meta 
            
            archivist.save_flip(f, path)
            
            # Auto-Select this project as active
            ACTIVE_FLIP = f
            
            return {"data": [None, {"status": "success", "path": path}]}
        except Exception as e:
            return {"data": [None, {"status": "error", "msg": str(e)}]}

    @app.post("/call/trigger_ingest")
    async def trigger_ingest(request: Request):
        global ACTIVE_FLIP
        body = await request.json()
        try:
            # 1. Identify Target
            target_file = None
            if body.get("data") and body["data"][0]:
                target_file = body["data"][0]
            elif os.listdir(PROJECTS_DIR):
                target_file = [f for f in os.listdir(PROJECTS_DIR) if f.endswith('.png')][0]
            
            if not target_file:
                return {"data": [None, {"status": "error", "msg": "No project found"}]}

            flip_path = os.path.join(PROJECTS_DIR, target_file)
            
            # 2. Load State
            flip_data = archivist.retrieve_flip(flip_path)
            if not flip_data: return {"data": [None, {"status": "error", "msg": "Load failed"}]}
            flip = Flip(state_dict=flip_data)
            
            count = 0
            
            # 3. Process Uploads
            if os.path.exists(UPLOAD_DIR):
                for fn in os.listdir(UPLOAD_DIR):
                    up_path = os.path.join(UPLOAD_DIR, fn)
                    try:
                        # CURATOR ACTION
                        data = curator.analyze_artifact(up_path)
                        artifact = Artifact(data)
                        
                        flip.artifacts[artifact.id] = artifact
                        curator.organize_flip(flip, artifact)
                        
                        count += 1
                        os.remove(up_path)
                    except Exception as e:
                        print(f"Ingest Error: {e}")

            # 4. Save & Update State
            archivist.save_flip(flip, flip_path)
            ACTIVE_FLIP = flip # Update global state with new artifacts
            
            return {"data": [None, {"status": "success", "count": count}]}
        except Exception as e:
            return {"data": [None, {"status": "error", "msg": str(e)}]}

    @app.post("/call/load_project")
    async def load_project(request: Request):
        global ACTIVE_FLIP
        body = await request.json()
        try:
            fname = body["data"][0]["filename"]
            path = os.path.join(PROJECTS_DIR, fname)
            
            data = archivist.retrieve_flip(path)
            if not data: return {"data": [None, {"status": "error"}]}
            
            # [FIX] SET GLOBAL STATE
            ACTIVE_FLIP = Flip(state_dict=data)
            print(f"[-] Context Switched to: {ACTIVE_FLIP.meta.get('title')}")
            
            return {"data": [None, {
                "status": "success", 
                "meta": ACTIVE_FLIP.meta,
                "index_count": len(ACTIVE_FLIP.pedagogical_index) 
            }]}
        except Exception as e:
            return {"data": [None, {"status": "error", "msg": str(e)}]}

    @app.post("/call/chat_json")
    async def chat_json(request: Request):
        global ACTIVE_FLIP
        body = await request.json()
        try:
            txt = body["data"][0]["text"]
            
            # [FIX] USE GLOBAL STATE
            # Use the currently loaded Flip. If None, create a blank one.
            current_flip = ACTIVE_FLIP if ACTIVE_FLIP else Flip()
            
            # Debug log to verify context
            print(f"[-] Chat Query: '{txt}' | Context: {current_flip.meta.get('title')}")
            
            reply, vis_path = choreographer.interact(txt, current_flip)
            
            vis = ""
            if vis_path: 
                # Create standard HTML tag for the test/frontend
                # In test environment, we just need the string to contain "img src"
                vis = f"<img src='{vis_path}'>"
            
            return {"data": [None, [], {"reply": reply, "visual": vis}]}
        except Exception as e:
            return {"data": [None, [], {"reply": f"Error: {e}", "visual": ""}]}

    @app.post("/call/get_global_outcomes")
    async def get_global_outcomes(request: Request):
        master_list = []
        if os.path.exists(PROJECTS_DIR):
            for fname in os.listdir(PROJECTS_DIR):
                if fname.endswith(".png"):
                    path = os.path.join(PROJECTS_DIR, fname)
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

    io = build_ui()
    app = gr.mount_gradio_app(app, io, path="/")
    return app

if __name__ == "__main__":
    print("[-] Vueltai Server v11.1 ONLINE")
    uvicorn.run(create_app(), host="0.0.0.0", port=8000) 