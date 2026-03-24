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
