"""
vueltai/ui.py
=========================================================
User Interface & API Layer (v7.1 Compatible)
Fixes:
- Removed specific Chatbot type to ensure compatibility.
- Moved CSS injection to avoid UserWarnings.
- Standardized chat history format.
"""
import gradio as gr
import json
import os
import shutil
from .core import Flip, Asset
from .storage import AssetStore, Archivist
from .ai import Choreographer

PROJECTS_DIR = "projects"
UPLOAD_DIR = "uploads"
os.makedirs(PROJECTS_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

def build_ui() -> gr.Blocks:
    store = AssetStore()
    choreographer = Choreographer()
    
    # CSS injected via HTML to avoid constructor warnings
    css_code = """
    <style>
        body, .gradio-container { background-color: #0f172a !important; color: #e2e8f0 !important; font-family: 'Segoe UI', sans-serif; }
        .asset-grid { background: #1e293b; padding: 15px; border-radius: 8px; border: 1px solid #334155; max-height: 400px; overflow-y: auto; display: flex; flex-wrap: wrap; gap: 10px; }
        button.primary { background-color: #4f46e5 !important; color: white !important; }
        textarea, input { background-color: #020617 !important; border: 1px solid #475569 !important; color: white !important; }
    </style>
    """

    with gr.Blocks(title="Vueltai Studio") as app:
        # Inject CSS
        gr.HTML(css_code)
        
        # --- SHARED STATE ---
        state = gr.State(None) # The Flip Object
        
        # --- LOGIC FUNCTIONS (SHARED) ---
        def core_list_projects():
            if not os.path.exists(PROJECTS_DIR): return []
            return [{"filename": f} for f in os.listdir(PROJECTS_DIR) if f.endswith('.png')]

        def core_load_project(filename):
            path = os.path.join(PROJECTS_DIR, filename)
            d = Archivist.load(path)
            if not d: return None, {"status": "error", "msg": "Invalid file"}
            f = Flip(state_dict=d)
            grid_html = "".join([a.get_card_html() for a in f.library.values()])
            return f, {"status": "success", "meta": f.meta, "html": grid_html}

        def core_save_meta(title, curator, desc, flip):
            if not flip: flip = Flip()
            flip.meta = {"title": title, "curator": curator, "description": desc}
            safe_title = "".join([c for c in title if c.isalnum()]).strip() or "untitled"
            path = os.path.join(PROJECTS_DIR, f"{safe_title}.png")
            Archivist.save(flip, path=path)
            return flip, path

        def core_ingest(flip):
            if not flip: flip = Flip()
            processed_count = 0
            if os.path.exists(UPLOAD_DIR):
                for fname in os.listdir(UPLOAD_DIR):
                    fpath = os.path.join(UPLOAD_DIR, fname)
                    try:
                        res = store.process_path(fpath, flip.library, False)
                        if "id" in res:
                            flip.library[res['id']] = Asset(res)
                            processed_count += 1
                        os.remove(fpath)
                    except: pass
            
            if flip.meta.get('title'):
                safe_title = "".join([c for c in flip.meta['title'] if c.isalnum()]).strip()
                path = os.path.join(PROJECTS_DIR, f"{safe_title}.png")
                Archivist.save(flip, path=path)
                
            grid = "".join([a.get_card_html() for a in flip.library.values()])
            return flip, f"Ingested {processed_count} files.", grid

        # ==========================================================
        # 1. GRADIO VISUAL STUDIO
        # ==========================================================
        gr.Markdown("## Vueltai Unified Studio")
        
        with gr.Tabs():
            # TEACHER
            with gr.Tab("Teacher Studio"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### Project Metadata")
                        t_title = gr.Textbox(label="Title")
                        t_curator = gr.Textbox(label="Curator")
                        t_desc = gr.TextArea(label="Description")
                        btn_save_meta = gr.Button("Save Project", variant="primary")
                        
                        gr.Markdown("### Ingestion")
                        t_files = gr.File(label="Direct Upload", file_count="multiple")
                        btn_ingest = gr.Button("Ingest Files")
                        lbl_status = gr.Label(show_label=False)

                    with gr.Column(scale=2):
                        gr.Markdown("### Library & Inspector")
                        t_grid = gr.HTML(elem_classes=["asset-grid"])
                        t_inspector = gr.TextArea(label="Inspector (Pedagogical Meta)", lines=10)

            # LEARNER
            with gr.Tab("Learner Simulator"):
                with gr.Row():
                    l_proj_dd = gr.Dropdown(label="Load Project", choices=[])
                    btn_l_load = gr.Button("Load")
                
                # FIXED: Removed 'type="messages"' to support all versions
                # Standard Gradio chatbot uses [[user, bot], [user, bot]] list format
                chatbot = gr.Chatbot(height=400, label="Simulation") 
                msg = gr.Textbox(label="Chat Input")
                visual_stage = gr.HTML(label="Visual Context")

        # ==========================================================
        # 2. GRADIO WIRING
        # ==========================================================
        
        def ui_save(t, c, d, f):
            f, path = core_save_meta(t, c, d, f)
            return f, f"Saved to {path}"
        btn_save_meta.click(ui_save, [t_title, t_curator, t_desc, state], [state, lbl_status])

        def ui_ingest_direct(files, f):
            if files:
                for file in files:
                    try:
                        # Gradio >= 4.0 file obj is different, checking path
                        fname = file.name if hasattr(file, 'name') else file
                        shutil.copy(fname, os.path.join(UPLOAD_DIR, os.path.basename(fname)))
                    except: pass
            f, msg, html = core_ingest(f)
            return f, msg, html
        btn_ingest.click(ui_ingest_direct, [t_files, state], [state, lbl_status, t_grid])

        def ui_refresh_projects():
            projs = core_list_projects()
            return gr.update(choices=[p['filename'] for p in projs])
        btn_l_load.click(ui_refresh_projects, [], [l_proj_dd]) 

        def ui_load_learner(fname):
            f, res = core_load_project(fname)
            if not f: return None, [], ""
            return f, [], f"Loaded {f.meta['title']}"
        btn_l_load.click(ui_load_learner, [l_proj_dd], [state, chatbot, lbl_status])

        def ui_chat(txt, hist, f):
            if not f: return hist, ""
            reply, src = choreographer.interact(txt, f)
            
            # FIXED: Using standard list-of-lists format
            if hist is None: hist = []
            hist.append([txt, reply])
            
            vis = ""
            if src:
                if src.startswith("http"): vis = f"<div style='text-align:center'><a href='{src}' target='_blank'>Open Cloud Asset</a></div>"
                else: vis = f"<img src='{src}' style='max-height:300px; margin:auto;'>"
            return hist, vis
        
        msg.submit(ui_chat, [msg, chatbot, state], [chatbot, visual_stage])


        # ==========================================================
        # 3. HEADLESS API WRAPPERS
        # ==========================================================
        api_json_in = gr.JSON(visible=False)
        api_json_out = gr.JSON(visible=False)

        def api_list_projects_wrapper():
            return {"data": [core_list_projects()]} 
        
        btn_api_list = gr.Button(visible=False)
        btn_api_list.click(api_list_projects_wrapper, [], [api_json_out], api_name="list_projects")

        def api_load_wrapper(data):
            fname = data.get("filename")
            f, res = core_load_project(fname)
            return f, {"status": res['status'], "meta": res.get("meta")}
        
        btn_api_load = gr.Button(visible=False)
        btn_api_load.click(api_load_wrapper, [api_json_in], [state, api_json_out], api_name="load_project")

        def api_save_wrapper(data, f):
            f, path = core_save_meta(data.get("title"), data.get("curator"), data.get("description"), f)
            return f, {"status": "success", "path": path}
        
        btn_api_save = gr.Button(visible=False)
        btn_api_save.click(api_save_wrapper, [api_json_in, state], [state, api_json_out], api_name="update_project_meta")

        def api_ingest_wrapper(f):
            f, msg, html = core_ingest(f)
            return f, {"status": "success", "msg": msg}
        
        btn_api_ingest = gr.Button(visible=False)
        btn_api_ingest.click(api_ingest_wrapper, [state], [state, api_json_out], api_name="trigger_ingest")

        def api_lib_wrapper(f):
            if not f or not f.library: return {"data": []}
            return {"data": [{"id": a.id, "name": a.name, "meta": a.pedagogical_meta} for a in f.library.values()]}
        
        btn_api_lib = gr.Button(visible=False)
        btn_api_lib.click(api_lib_wrapper, [state], [api_json_out], api_name="get_library_json")

        def api_chat_wrapper(data, f, hist):
            txt = data.get("text")
            if not f: return f, hist, {"reply": "Project not loaded."}
            reply, src = choreographer.interact(txt, f)
            
            # Note: We return JSON for the API, we don't necessarily update the Gradio component state here
            # unless we want to keep them in sync. For headless, we usually just return the strings.
            vis = ""
            if src:
                if src.startswith("http"): vis = f"<div style='text-align:center'><a href='{src}' target='_blank'>Open Cloud Asset</a></div>"
                else: vis = f"<img src='{src}' style='max-height:300px; margin:auto;'>"
                
            return f, hist, {"reply": reply, "visual": vis}
        
        btn_api_chat = gr.Button(visible=False)
        btn_api_chat.click(api_chat_wrapper, [api_json_in, state, chatbot], [state, chatbot, api_json_out], api_name="chat_json")

    return app