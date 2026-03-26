"""
vueltai/ui.py
=============================================================================
User Interface & API Layer
Fixes applied:
- CSS moved to gr.Blocks(css=) parameter (removes UserWarnings from gr.HTML injection).
- btn_l_load no longer double-wired; refresh and load are separate buttons.
- Send button properly wired to chat handler.
- Message textbox cleared after each submission.
- gr.Label replaced with gr.Textbox(interactive=False) for status messages.
- Removed invisible API wrapper components (FastAPI endpoints in run_vueltai.py
  already provide all required headless API access).
=============================================================================
"""
import gradio as gr
import os
import shutil
from .core import Flip, Asset
from .storage import AssetStore, Archivist
from .ai import Choreographer

PROJECTS_DIR = "projects"
UPLOAD_DIR = "uploads"
os.makedirs(PROJECTS_DIR, exist_ok=True)
os.makedirs(UPLOAD_DIR, exist_ok=True)

# FIX: CSS belongs in gr.Blocks(css=), not injected via gr.HTML()
_CSS = """
body, .gradio-container { background-color: #0f172a !important; color: #e2e8f0 !important; font-family: 'Segoe UI', sans-serif; }
.asset-grid { background: #1e293b; padding: 15px; border-radius: 8px; border: 1px solid #334155; max-height: 400px; overflow-y: auto; display: flex; flex-wrap: wrap; gap: 10px; }
"""


def build_ui() -> gr.Blocks:
    store = AssetStore()
    choreographer = Choreographer()

    with gr.Blocks(title="Vueltai Studio", css=_CSS) as app:

        # --- SHARED STATE ---
        state = gr.State(None)  # The active Flip object

        # --- SHARED LOGIC ---

        def core_list_projects():
            if not os.path.exists(PROJECTS_DIR):
                return []
            return [f for f in os.listdir(PROJECTS_DIR) if f.endswith('.png')]

        def core_load_project(filename):
            path = os.path.join(PROJECTS_DIR, filename)
            d = Archivist.load(path)
            if not d:
                return None, "Error: invalid project file."
            f = Flip(state_dict=d)
            grid_html = "".join([a.get_card_html() for a in f.library.values()])
            return f, f"Loaded: {f.meta.get('title', filename)}", grid_html

        def core_save_meta(title, curator, desc, flip):
            if not flip:
                flip = Flip()
            flip.meta = {"title": title, "curator": curator, "description": desc}
            safe_title = "".join([c for c in title if c.isalnum()]).strip() or "untitled"
            path = os.path.join(PROJECTS_DIR, f"{safe_title}.png")
            Archivist.save(flip, path=path)
            return flip, f"Saved to {path}"

        def core_ingest(files, flip):
            if not flip:
                flip = Flip()
            if files:
                for file in files:
                    try:
                        fname = file.name if hasattr(file, 'name') else file
                        shutil.copy(fname, os.path.join(UPLOAD_DIR, os.path.basename(fname)))
                    except Exception as e:
                        print(f"Copy error: {e}")
            processed = 0
            for fname in os.listdir(UPLOAD_DIR):
                fpath = os.path.join(UPLOAD_DIR, fname)
                try:
                    res = store.process_path(fpath, flip.library, False)
                    if "id" in res:
                        flip.library[res['id']] = Asset(res)
                        processed += 1
                    os.remove(fpath)
                except Exception as e:
                    print(f"Ingest error: {e}")
            if flip.meta.get('title'):
                safe = "".join([c for c in flip.meta['title'] if c.isalnum()]).strip()
                Archivist.save(flip, path=os.path.join(PROJECTS_DIR, f"{safe}.png"))
            grid = "".join([a.get_card_html() for a in flip.library.values()])
            return flip, f"Ingested {processed} file(s).", grid

        # ======================================================
        # LAYOUT
        # ======================================================
        gr.Markdown("## Vueltai Unified Studio")

        with gr.Tabs():

            # --------------------------------------------------
            # TAB 1 — TEACHER STUDIO
            # --------------------------------------------------
            with gr.Tab("Teacher Studio"):
                with gr.Row():
                    with gr.Column(scale=1):
                        gr.Markdown("### Project Metadata")
                        t_title = gr.Textbox(label="Title")
                        t_curator = gr.Textbox(label="Curator")
                        t_desc = gr.Textbox(label="Description", lines=4)
                        btn_save_meta = gr.Button("Save Project", variant="primary")
                        # FIX: use Textbox(interactive=False) instead of gr.Label
                        lbl_save_status = gr.Textbox(label="Status", interactive=False, show_label=False)

                        gr.Markdown("### Ingestion")
                        t_files = gr.File(label="Upload Files", file_count="multiple")
                        btn_ingest = gr.Button("Ingest Files")
                        lbl_ingest_status = gr.Textbox(label="Ingest Status", interactive=False, show_label=False)

                    with gr.Column(scale=2):
                        gr.Markdown("### Asset Library")
                        t_grid = gr.HTML(elem_classes=["asset-grid"])
                        t_asset_dd = gr.Dropdown(label="Select asset to inspect", choices=[], interactive=True)
                        t_inspector = gr.Textbox(label="Pedagogical Metadata", lines=8, interactive=False)

            # --------------------------------------------------
            # TAB 2 — LEARNER SIMULATOR
            # --------------------------------------------------
            with gr.Tab("Learner Simulator"):
                with gr.Row():
                    l_proj_dd = gr.Dropdown(label="Select Project", choices=[], interactive=True)
                    # FIX: separate buttons so both actions can be wired independently
                    btn_refresh_projects = gr.Button("Refresh List")
                    btn_load_project = gr.Button("Load Selected", variant="primary")

                # FIX: use Textbox(interactive=False) for status
                lbl_load_status = gr.Textbox(label="Load Status", interactive=False, show_label=False)
                learner_info = gr.HTML(label="Loaded Project Assets", visible=False)
                chatbot = gr.Chatbot(height=400, label="Simulation")
                with gr.Row():
                    msg = gr.Textbox(label="Your message", scale=4, placeholder="Ask a question...")
                    btn_send = gr.Button("Send", variant="primary", scale=1)
                visual_stage = gr.HTML(label="Visual Context")

        # ======================================================
        # WIRING
        # ======================================================

        # Teacher: Save
        def ui_save(t, c, d, f):
            f, status = core_save_meta(t, c, d, f)
            return f, status

        btn_save_meta.click(
            ui_save,
            inputs=[t_title, t_curator, t_desc, state],
            outputs=[state, lbl_save_status]
        )

        # Teacher: Ingest
        def ui_ingest(files, f):
            f, status, html = core_ingest(files, f)
            choices = [(a.name, a.id) for a in f.library.values()] if f else []
            return f, status, html, gr.update(choices=choices, value=None), ""

        btn_ingest.click(
            ui_ingest,
            inputs=[t_files, state],
            outputs=[state, lbl_ingest_status, t_grid, t_asset_dd, t_inspector]
        )

        # Teacher: Asset inspector
        def ui_inspect_asset(asset_id, f):
            if not f or not asset_id or asset_id not in f.library:
                return ""
            return f.library[asset_id].pedagogical_meta

        t_asset_dd.change(ui_inspect_asset, inputs=[t_asset_dd, state], outputs=[t_inspector])

        # Learner: Refresh project list
        # FIX: was double-wired onto btn_l_load; now a dedicated button
        def ui_refresh_projects():
            choices = core_list_projects()
            return gr.update(choices=choices)

        btn_refresh_projects.click(
            ui_refresh_projects,
            inputs=[],
            outputs=[l_proj_dd]
        )

        # Learner: Load selected project
        def ui_load_project(fname, f):
            if not fname:
                return f, "No project selected.", [], gr.update(visible=False)
            loaded_flip, status, grid_html = core_load_project(fname)
            if not loaded_flip:
                return f, status, [], gr.update(visible=False)
            # Show asset grid inside the learner tab (not the teacher's t_grid)
            return loaded_flip, status, [], gr.update(value=grid_html, visible=True)

        btn_load_project.click(
            ui_load_project,
            inputs=[l_proj_dd, state],
            outputs=[state, lbl_load_status, chatbot, learner_info]
        )

        # Learner: Chat
        def ui_chat(txt, hist, f):
            if not f or not txt:
                return hist, "", ""
            reply, src = choreographer.interact(txt, f)
            if hist is None:
                hist = []
            hist.append([txt, reply])
            vis = ""
            if src:
                if src.startswith("http"):
                    vis = f"<div style='text-align:center'><a href='{src}' target='_blank'>Open Cloud Asset</a></div>"
                else:
                    vis = f"<img src='{src}' style='max-height:300px; border-radius:8px; margin:auto; display:block;'>"
            # FIX: return empty string to clear the message input
            return hist, "", vis

        # FIX: wire both Enter-submit and Send button click
        msg.submit(ui_chat, inputs=[msg, chatbot, state], outputs=[chatbot, msg, visual_stage])
        btn_send.click(ui_chat, inputs=[msg, chatbot, state], outputs=[chatbot, msg, visual_stage])

    return app
