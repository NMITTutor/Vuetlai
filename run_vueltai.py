"""
run_vueltai.py
=============================================================================
Vueltai Server (v12.0 — SQLite Storage)
-----------------------------------------------------------------------------
Changes from v11.1:
- Artifact renamed to Asset throughout.
- Archivist now backed by SQLite (vueltai.db) instead of PNG steganography.
- get_global_outcomes uses archivist.list_flips() instead of scanning .png files.
- trigger_ingest uses list_flips() to find target project.
- Path strings kept for backward compat but are mapped to flip IDs internally.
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
from vueltai.domain import Flip, Asset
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
            safe_title = "".join([c for c in meta.get('title', '') if c.isalnum()]) or "Untitled"
            flip_path = os.path.join(PROJECTS_DIR, f"{safe_title}.png")

            # Preserve assets if updating an existing flip
            existing = archivist.retrieve_flip(flip_path)
            if existing:
                f = Flip(state_dict=existing)
                f.meta = meta
            else:
                f = Flip()
                f.meta = meta

            archivist.save_flip(f, flip_path)

            # Auto-select this project as active
            ACTIVE_FLIP = f

            return {"data": [None, {"status": "success", "path": flip_path}]}
        except Exception as e:
            return {"data": [None, {"status": "error", "msg": str(e)}]}

    @app.post("/call/trigger_ingest")
    async def trigger_ingest(request: Request):
        global ACTIVE_FLIP
        body = await request.json()
        try:
            # 1. Identify target flip
            target_path = None
            if body.get("data") and body["data"][0]:
                target_path = os.path.join(PROJECTS_DIR, body["data"][0])
            else:
                # Pick the most recent flip from the database
                flips = archivist.list_flips()
                if flips:
                    target_path = os.path.join(PROJECTS_DIR, f"{flips[0]['id']}.png")

            if not target_path:
                return {"data": [None, {"status": "error", "msg": "No project found"}]}

            # 2. Load state
            flip_data = archivist.retrieve_flip(target_path)
            if not flip_data:
                return {"data": [None, {"status": "error", "msg": "Load failed"}]}
            flip = Flip(state_dict=flip_data)

            count = 0

            # 3. Process uploads
            if os.path.exists(UPLOAD_DIR):
                for fn in os.listdir(UPLOAD_DIR):
                    up_path = os.path.join(UPLOAD_DIR, fn)
                    try:
                        data = curator.analyze_artifact(up_path)
                        asset = Asset(data)

                        flip.artifacts[asset.id] = asset
                        curator.organize_flip(flip, asset)

                        count += 1
                        os.remove(up_path)
                    except Exception as e:
                        print(f"Ingest Error: {e}")

            # 4. Save & update global state
            archivist.save_flip(flip, target_path)
            ACTIVE_FLIP = flip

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
            if not data:
                return {"data": [None, {"status": "error"}]}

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
            current_flip = ACTIVE_FLIP if ACTIVE_FLIP else Flip()
            print(f"[-] Chat Query: '{txt}' | Context: {current_flip.meta.get('title')}")

            reply, vis_path = choreographer.interact(txt, current_flip)

            vis = ""
            if vis_path:
                vis = f"<img src='{vis_path}'>"

            return {"data": [None, [], {"reply": reply, "visual": vis}]}
        except Exception as e:
            return {"data": [None, [], {"reply": f"Error: {e}", "visual": ""}]}

    @app.post("/call/get_global_outcomes")
    async def get_global_outcomes(request: Request):
        """
        Build the global curriculum map from all Flips in the database.
        Uses archivist.list_flips() — no more scanning the projects/ dir.
        """
        master_list = []
        for flip_summary in archivist.list_flips():
            title = flip_summary["title"] or flip_summary["id"]
            index = flip_summary.get("pedagogical_index", {})
            # The frontend uses 'project_file' to load a flip via load_project
            # We keep the .png suffix so the path→ID mapping still works.
            fake_fname = f"{flip_summary['id']}.png"

            for outcome, art_ids in index.items():
                master_list.append({
                    "outcome": outcome,
                    "project_file": fake_fname,
                    "project_title": title,
                    "asset_count": len(art_ids),
                })

        master_list.sort(key=lambda x: x['outcome'])
        return {"data": [master_list]}

    io = build_ui()
    app = gr.mount_gradio_app(app, io, path="/")
    return app


if __name__ == "__main__":
    print("[-] Vueltai Server v12.0 ONLINE (SQLite Storage)")
    uvicorn.run(create_app(), host="0.0.0.0", port=8000)
