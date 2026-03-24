"""
Vueltai: Intelligent Blended Learning Orchestrator (v5.1)
=========================================================
Author: Flip Systems Engineering
Status: Production Candidate (Professional Edition)
Date: 2026

Description:
    Vueltai converts raw folders of mixed media (documents, images, videos) 
    into interactive, "Alive" learning artifacts.
    
    This system features a "Deep Recursive Ingestion" pipeline that:
    1. Flattens and unpacks uploaded directories and ZIP archives.
    2. Extracts text context and visual data from every file.
    3. Performs AI-driven pedagogical analysis (AWS Nova 2 Lite).
    4. Stores assets via a hybrid Cloud/Local architecture.
    5. Provides a professional dashboard for editing metadata and generating scripts.

Architecture Components:
    - TextExtractor: Multimodal content parsing.
    - DeepAnalyzer: AWS Bedrock interface for pedagogical intelligence.
    - AssetStore: Infrastructure management (S3/Local) and processing pipeline.
    - Flip/Asset/Archivist: Domain model and PNG-DB persistence layer.
    - Choreographer: AI instructional design engine.

Dependencies:
    pip install gradio boto3 pillow pypdf python-docx
"""

import gradio as gr
import boto3
import json
import uuid
import logging
import base64
import os
import zipfile
import concurrent.futures
from typing import List, Dict, Any, Optional

# Image Processing
from PIL import Image, PngImagePlugin

# AWS Error Handling
from botocore.exceptions import ClientError, NoCredentialsError

# Configure Logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("Vueltai")


# ==============================================================================
# PART 1: THE ROBUST UNPACKER
# ==============================================================================

def flatten_uploads(file_objs) -> List[str]:
    """
    Recursively processes a list of file objects from the UI.
    It unpacks ZIP archives and traverses directory structures to return 
    a flat list of valid file paths for processing.

    Args:
        file_objs (List): List of Gradio file objects.

    Returns:
        List[str]: A flat list of absolute file paths on the local disk.
    """
    if not file_objs: 
        return []
    
    flat_paths = []
    
    for f_obj in file_objs:
        path = f_obj.name
        filename = os.path.basename(path)
        
        # Filter System Junk
        if filename.startswith(".") or filename == "__MACOSX" or filename == ".DS_Store":
            continue

        # Case A: ZIP Archive (Case Insensitive)
        if filename.lower().endswith('.zip'):
            try:
                # Create a unique extraction directory
                extract_dir = os.path.join(os.path.dirname(path), f"unzip_{uuid.uuid4()}")
                with zipfile.ZipFile(path, 'r') as zip_ref:
                    zip_ref.extractall(extract_dir)
                
                # Recursively walk the extracted contents
                for root, dirs, files in os.walk(extract_dir):
                    for name in files:
                        if name.startswith(".") or name == "__MACOSX" or name == ".DS_Store": 
                            continue
                        flat_paths.append(os.path.join(root, name))
            except Exception as e:
                logger.error(f"Unzip failed for {filename}: {e}")

        # Case B: Directory (Recursion)
        elif os.path.isdir(path):
            for root, dirs, files in os.walk(path):
                for name in files:
                    if name.startswith(".") or name == "__MACOSX" or name == ".DS_Store": 
                        continue
                    flat_paths.append(os.path.join(root, name))
                    
        # Case C: Standard File
        else:
            flat_paths.append(path)
                
    return flat_paths


# ==============================================================================
# PART 2: DOCUMENT INTELLIGENCE
# ==============================================================================

class TextExtractor:
    """
    Responsible for opening files and extracting readable text content
    to provide context for the AI Analyzer.
    """

    @staticmethod
    def extract(path: str, ext: str) -> str:
        """
        Reads file content based on extension.

        Args:
            path (str): File path.
            ext (str): File extension (lower case).

        Returns:
            str: Extracted text content (truncated to 15k chars).
        """
        try:
            # Plain Text / Code / Data
            if ext in ['txt', 'md', 'py', 'js', 'html', 'xml', 'json', 'css', 'csv', 'yaml', 'sh', 'sql']:
                with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                    return f.read()[:15000]

            # PDF Documents
            elif ext == 'pdf':
                try:
                    import pypdf
                    reader = pypdf.PdfReader(path)
                    text = ""
                    for page in reader.pages:
                        text += page.extract_text() + "\n"
                    return text[:15000]
                except ImportError:
                    return "[System: Library 'pypdf' missing]"
            
            # Word Documents
            elif ext == 'docx':
                try:
                    import docx
                    doc = docx.Document(path)
                    return "\n".join([p.text for p in doc.paragraphs])[:15000]
                except ImportError:
                    return "[System: Library 'python-docx' missing]"

            return "" 
        except Exception:
            return ""


# ==============================================================================
# PART 3: DEEP ANALYZER
# ==============================================================================

class DeepAnalyzer:
    """
    Interface to AWS Bedrock (Nova 2 Lite).
    Performs pedagogical analysis on multimodal assets.
    """
    def __init__(self):
        self.client = boto3.client("bedrock-runtime", region_name="us-east-1")
        self.model_id = "amazon.nova-lite-v1:0"

    def analyze(self, filename: str, text_content: str = None, image_bytes: bytes = None) -> str:
        """
        Generates a technical description and learning outcomes.

        Args:
            filename (str): Name of the file.
            text_content (str): Extracted text context.
            image_bytes (bytes): Binary image data.

        Returns:
            str: AI generated analysis.
        """
        content_block = []
        
        # Add Text Context
        if text_content:
            content_block.append({
                "text": f"DOCUMENT CONTENT ({filename}):\n{text_content[:5000]}\n"
            })
            
        # Add Image Context
        if image_bytes:
            ext = filename.split('.')[-1].lower()
            if ext in ['jpg', 'jpeg', 'png', 'gif', 'webp']:
                content_block.append({
                    "image": {
                        "format": "jpeg" if ext=='jpg' else ext,
                        "source": {"bytes": image_bytes}
                    }
                })
        
        # Pedagogical Prompt
        prompt = (
            f"Asset Name: {filename}\n"
            "TASK: Analyze this file for a vocational training module.\n"
            "1. Description: Briefly describe the technical content.\n"
            "2. Learning Outcomes: List 2-3 specific learning outcomes.\n"
            "Output plain text only. Keep it concise."
        )
        content_block.append({"text": prompt})

        try:
            response = self.client.converse(
                modelId=self.model_id,
                messages=[{"role": "user", "content": content_block}],
                inferenceConfig={"temperature": 0.3}
            )
            return response['output']['message']['content'][0]['text']
        except Exception as e:
            return f"AI Analysis Failed: {str(e)}"


# ==============================================================================
# PART 4: ASSET STORE (Infrastructure)
# ==============================================================================

class AssetStore:
    """
    Manages file storage and the processing pipeline.
    Handles auto-provisioning of S3 buckets and hybrid storage logic.
    """
    EMBED_LIMIT = 2 * 1024 * 1024 # 2MB

    def __init__(self, bucket_prefix="vueltai-assets"):
        self.s3 = boto3.client('s3')
        self.sts = boto3.client('sts')
        self.bucket = None
        self.region = None
        self.analyzer = DeepAnalyzer()
        
        # Auto-Provision Logic
        try:
            caller = self.sts.get_caller_identity()
            self.region = self.s3.meta.region_name
            self.bucket = f"{bucket_prefix}-{caller['Account']}-{self.region}"
            self._ensure_bucket()
        except NoCredentialsError:
            logger.warning("AWS Credentials missing. Cloud features disabled.")
        except Exception:
            pass

    def _ensure_bucket(self):
        """Checks for S3 bucket existence and creates it if missing."""
        try:
            self.s3.head_bucket(Bucket=self.bucket)
        except ClientError:
            cfg = {'LocationConstraint': self.region} if self.region != 'us-east-1' else {}
            self.s3.create_bucket(Bucket=self.bucket, CreateBucketConfiguration=cfg)

    def process_path(self, file_path: str, current_library: Dict, force_redo: bool) -> Dict:
        """
        Processes a single file path: Extraction -> Analysis -> Storage.
        Includes guard clauses to ignore directories.

        Args:
            file_path (str): Absolute path to the file.
            current_library (Dict): Current state of assets (for duplicate checking).
            force_redo (bool): If True, ignores duplicate checks.

        Returns:
            Dict: Asset data structure.
        """
        try:
            # GUARD: Never process a directory as a file
            if os.path.isdir(file_path):
                return {"error": "Path is a directory, skipped."}

            orig_name = os.path.basename(file_path)
            
            # 1. Duplicate Check
            existing_id = None
            for uid, asset in current_library.items():
                if asset.name == orig_name:
                    existing_id = uid
                    break
            
            # If exists and not forced, skip expensive analysis
            if existing_id and not force_redo:
                return {"status": "SKIPPED", "name": orig_name, "id": existing_id}

            # 2. Extract & Analyze
            file_size = os.path.getsize(file_path)
            ext = orig_name.split('.')[-1].lower()
            
            text_context = TextExtractor.extract(file_path, ext)
            
            img_bytes = None
            if ext in ['png', 'jpg', 'jpeg', 'gif', 'webp']:
                with open(file_path, "rb") as f: 
                    img_bytes = f.read()
            
            analysis_result = self.analyzer.analyze(orig_name, text_context, img_bytes)
            
            # 3. Store (Embed vs S3)
            storage_meta = {}
            if file_size < self.EMBED_LIMIT and (img_bytes or text_context):
                with open(file_path, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode('utf-8')
                mime = f"image/{ext}" if img_bytes else "text/plain"
                storage_meta = {"type": "EMBEDDED", "mime": mime, "data": b64, "name": orig_name}
            elif self.bucket:
                object_key = f"assets/{uuid.uuid4()}_{orig_name}"
                self.s3.upload_file(file_path, self.bucket, object_key)
                url = f"https://{self.bucket}.s3.{self.region}.amazonaws.com/{object_key}"
                storage_meta = {"type": "S3", "url": url, "name": orig_name}
            else:
                return {"error": "File too large and Cloud Storage is unavailable."}

            final_id = existing_id if existing_id else str(uuid.uuid4())[:8]
            
            return {
                "id": final_id,
                "storage": storage_meta,
                "text_content": text_context,
                "pedagogical_meta": analysis_result,
                "status": "UPDATED"
            }
        except Exception as e:
            return {"error": str(e)}


# ==============================================================================
# PART 5: DOMAIN OBJECTS
# ==============================================================================

class Asset:
    """Represents a learning asset (document or media)."""
    def __init__(self, data: Dict):
        self.id = data.get('id')
        self.storage = data.get('storage', {})
        self.name = self.storage.get('name', 'Unknown')
        self.pedagogical_meta = data.get('pedagogical_meta', '')
        self.text_content = data.get('text_content', '')

    def to_dict(self) -> Dict:
        return vars(self)

    def get_card_html(self) -> str:
        """Generates HTML representation for the UI grid."""
        stype = self.storage.get('type')
        
        # Text-based icons instead of emojis
        type_label = "DOC"
        if "image" in self.storage.get('mime', ''): type_label = "IMG"
        elif stype == "S3": type_label = "CLOUD"
        
        desc = self.pedagogical_meta[:80] + "..." if self.pedagogical_meta else "Analyzing..."
        
        return f"""
        <div style="border:1px solid #475569; background:#1e293b; padding:10px; margin:5px; width:200px; display:inline-block; vertical-align:top; border-radius:6px; color:#e2e8f0; font-family:sans-serif;">
            <div style="text-align:center; margin-bottom:5px; font-weight:bold; color:#94a3b8; border:1px solid #334155; border-radius:4px; font-size:10px;">{type_label}</div>
            <div style="font-weight:bold; font-size:12px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis;">{self.name}</div>
            <div style="font-size:10px; color:#94a3b8; margin-top:5px; height:45px; overflow:hidden;">{desc}</div>
        </div>
        """

class Flip:
    """Domain object representing the entire lesson state."""
    def __init__(self, state_dict=None):
        if state_dict:
            self.mode = state_dict.get('mode', 'TEACHER')
            self.script = state_dict['script']
            self.library = {k: Asset(v) for k,v in state_dict['library'].items()}
            self.history = state_dict['history']
            self.pointer = state_dict['pointer']
        else:
            self.mode = 'TEACHER'
            self.script = []
            self.library = {}
            self.history = []
            self.pointer = 0
            
        self.client = boto3.client("bedrock-runtime", region_name="us-east-1")

    def serialize(self) -> Dict:
        return {
            "mode": self.mode,
            "script": self.script,
            "library": {k: v.to_dict() for k,v in self.library.items()},
            "history": self.history,
            "pointer": self.pointer
        }
    
    def set_mode(self, m: str): 
        self.mode = m.upper()

    def revert(self): 
        self.mode = 'TEACHER'

    def interact(self, user_in: str) -> tuple:
        """Learner interaction loop."""
        if self.pointer >= len(self.script): 
            return "Lesson Complete.", None
        
        step = self.script[self.pointer]
        asset = self.library.get(step['asset_id'])
        
        sys = [{"text": f"""
        PERSONA: {step['actor_name']} ({step['role']}).
        INSTRUCTION: {step['instruction']}
        KNOWLEDGE BASE: {asset.pedagogical_meta}
        SOURCE CONTEXT: {asset.text_content[:2000]}
        """}]
        
        msgs = [{"role":"user", "content":[{"text": user_in}]}]
        
        try:
            resp = self.client.converse(
                modelId="amazon.nova-lite-v1:0", 
                messages=msgs, 
                system=sys
            )
            reply = resp['output']['message']['content'][0]['text']
        except Exception:
            reply = "Connection Error."

        self.history.append({"role":"user", "txt":user_in})
        self.history.append({"role":"assistant", "txt":reply})
        
        src = None
        if asset.storage.get('type') == 'EMBEDDED':
            src = f"data:{asset.storage['mime']};base64,{asset.storage['data']}"
        elif asset.storage.get('type') == 'S3':
            src = asset.storage['url']
            
        return reply, src

class Archivist:
    """Persistence layer using PNG Steganography."""
    KEY = "VUELTAI_DATA"

    @staticmethod
    def save(flip, path="vueltai.png") -> str:
        try:
            data = json.dumps(flip.serialize())
            # Indigo for Teacher, Green for Learner
            color = (67, 56, 202) if flip.mode == "TEACHER" else (6, 78, 59)
            img = Image.new('RGB', (800, 400), color=color)
            meta = PngImagePlugin.PngInfo()
            meta.add_text(Archivist.KEY, data)
            img.save(path, "PNG", pnginfo=meta)
            return path
        except Exception:
            return None

    @staticmethod
    def load(path) -> Optional[Dict]:
        try:
            img = Image.open(path)
            img.load()
            if not hasattr(img, 'text') or Archivist.KEY not in img.text: 
                return None
            return json.loads(img.text.get(Archivist.KEY))
        except Exception:
            return None

class Choreographer:
    """AI Instructional Designer."""
    def __init__(self):
        self.client = boto3.client("bedrock-runtime", region_name="us-east-1")
    
    def compose(self, intent: str, library: Dict) -> List[Dict]:
        """Generates a lesson script from assets."""
        if not library: return []
        
        ctx = "\n".join([f"ID: {a.id} | Name: {a.name} | Analysis: {a.pedagogical_meta}" for a in library.values()])
        
        prompt = [{"text": f"""
        Intent: {intent}
        Assets: {ctx}
        Task: Create a 3-step lesson script.
        Format: JSON List of objects with keys: step, asset_id, actor_name, role, instruction.
        """}]
        
        try:
            r = self.client.converse(
                modelId="amazon.nova-lite-v1:0", 
                messages=[{"role":"user", "content":prompt}]
            )
            clean = r['output']['message']['content'][0]['text'].replace("```json","").replace("```","").strip()
            return json.loads(clean)
        except Exception:
            return []


# ==============================================================================
# PART 6: UI CONSTRUCTION (Gradio)
# ==============================================================================

def build_ui():
    """Builds the Vueltai User Interface."""
    store = AssetStore()
    choreographer = Choreographer()
    
    # CSS: Dark Mode Professional
    css = """
    body, .gradio-container { background-color: #0f172a !important; color: #e2e8f0 !important; font-family: 'Inter', sans-serif; }
    h1 { color: #818cf8 !important; }
    .asset-grid { background: #1e293b; padding: 15px; border-radius: 8px; border: 1px solid #334155; max-height: 400px; overflow-y: auto; display: flex; flex-wrap: wrap; gap: 10px; }
    button.primary { background-color: #4f46e5 !important; color: white !important; font-weight: bold; }
    textarea, input { background-color: #020617 !important; border: 1px solid #475569 !important; color: white !important; }
    """

    with gr.Blocks(title="Vueltai Professional", css=css) as app:
        
        state = gr.State(None) # Holds Domain Object

        gr.Markdown("# Vueltai")
        gr.Markdown("Intelligent Blended Learning Orchestrator")

        with gr.Tabs():
            # --- TAB 1: STUDIO (Teacher) ---
            with gr.Tab("Studio"):
                with gr.Row():
                    btn_new = gr.Button("Create New Project", variant="secondary")
                    img_load = gr.Image(label="Load Project Card", type="filepath", height=100)
                    btn_load_go = gr.Button("Load Project")

                # INGESTION SECTION
                # Note: Using standard Group here, visibility handled via update()
                with gr.Group(visible=False) as grp_ingest:
                    gr.Markdown("### 1. Asset Warehouse")
                    with gr.Row():
                        # Left Column: Upload
                        with gr.Column(scale=1):
                            gr.Markdown("#### Import Assets")
                            files_in = gr.File(label="Upload Folders/ZIPs/Files", file_count="directory")
                            chk_redo = gr.Checkbox(label="Force Re-Analysis", value=False)
                            btn_process = gr.Button("Ingest and Analyze", variant="primary")
                            lbl_status = gr.Label(value="Ready", show_label=False)

                        # Right Column: Inspector
                        with gr.Column(scale=1):
                            gr.Markdown("#### Asset Inspector")
                            drp_assets = gr.Dropdown(label="Select Asset to Edit", choices=[])
                            txt_editor = gr.TextArea(label="Pedagogical Metadata (Editable)", lines=8)
                            with gr.Row():
                                btn_save_edit = gr.Button("Save Changes")
                                btn_delete = gr.Button("Delete Asset", variant="stop")

                    gr.Markdown("#### Library Overview")
                    lib_html = gr.HTML(elem_classes=["asset-grid"])
                    btn_next = gr.Button("Next Step: Choreography")

                # SCRIPT SECTION
                with gr.Group(visible=False) as grp_script:
                    gr.Markdown("### 2. Choreography")
                    txt_intent = gr.Textbox(label="Pedagogical Intent")
                    btn_compose = gr.Button("Generate Script", variant="primary")
                    
                    # Editable Script
                    script_editor = gr.Code(label="Lesson Script (Editable JSON)", language="json", interactive=True)
                    
                    btn_next_pub = gr.Button("Next Step: Publish")

                # PUBLISH SECTION
                with gr.Group(visible=False) as grp_pub:
                    gr.Markdown("### 3. Publication")
                    btn_pub = gr.Button("Publish Project Card")
                    img_pub = gr.Image(label="Final Artifact")

            # --- TAB 2: PLAYER (Learner) ---
            with gr.Tab("Player"):
                p_img = gr.Image(label="Load Card", type="filepath", height=100)
                p_btn = gr.Button("Start Lesson")
                p_chat = gr.Chatbot(height=350, label="Chat History")
                p_txt = gr.Textbox(label="Response")
                p_html = gr.HTML()

        # --- LOGIC ---

        def refresh_ui(flip):
            """Updates dropdown and grid view."""
            if not flip or not flip.library: 
                return gr.update(choices=[], value=None), ""
            choices = [(a.name, a.id) for a in flip.library.values()]
            html = "".join([a.get_card_html() for a in flip.library.values()])
            return gr.update(choices=choices), html

        def start_new(): 
            """Resets UI to clean state."""
            # Returning gr.update() ensures compatibility with all versions
            return [
                Flip(), 
                gr.update(visible=True),   # grp_ingest
                gr.update(visible=False),  # grp_script
                gr.update(visible=False),  # grp_pub
                "", 
                gr.update(choices=[], value=None), 
                ""
            ]
        
        def load_existing(path):
            """Loads project from PNG."""
            d = Archivist.load(path)
            if not d: return [None]*6
            f = Flip(state_dict=d); f.revert()
            dd, h = refresh_ui(f)
            return [
                f, 
                gr.update(visible=True), 
                gr.update(visible=False), 
                gr.update(visible=False), 
                h, 
                dd
            ]

        def process_batch(file_objs, force_redo, flip):
            """Handles recursive ingestion and analysis."""
            if not flip: flip = Flip()
            if not file_objs: 
                dd, h = refresh_ui(flip)
                return flip, "No files provided.", h, dd
            
            # 1. Flatten Folders
            real_files = flatten_uploads(file_objs)
            
            processed, skipped = 0, 0
            
            # 2. Threaded Processing
            with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
                futures = [executor.submit(store.process_path, path, flip.library, force_redo) for path in real_files]
                for future in concurrent.futures.as_completed(futures):
                    res = future.result()
                    if "error" in res: continue
                    if res.get("status") == "SKIPPED": 
                        skipped += 1
                        continue
                    
                    asset = Asset(res)
                    flip.library[asset.id] = asset
                    processed += 1
            
            msg = f"Processing Complete: {processed} new, {skipped} skipped."
            dd, h = refresh_ui(flip)
            return flip, msg, h, dd

        def load_details(asset_id, flip):
            return flip.library[asset_id].pedagogical_meta if (flip and asset_id in flip.library) else ""

        def save_details(asset_id, text, flip):
            if flip and asset_id in flip.library:
                flip.library[asset_id].pedagogical_meta = text
                dd, h = refresh_ui(flip)
                return flip, h, "Changes Saved."
            return flip, "", "Error."

        def delete_asset(asset_id, flip):
            if flip and asset_id in flip.library:
                del flip.library[asset_id]
                dd, h = refresh_ui(flip)
                return flip, h, dd, "Asset Deleted.", ""
            return flip, "", gr.update(), "Error.", ""

        def compose(intent, flip):
            if not flip: return None, ""
            s = choreographer.compose(intent, flip.library)
            flip.script = s
            return flip, json.dumps(s, indent=2)

        def save_manual_script(code_str, flip):
            try: flip.script = json.loads(code_str)
            except: pass
            return flip

        def publish(flip):
            flip.set_mode('LEARNER')
            return Archivist.save(flip)

        def p_start(path):
            d = Archivist.load(path)
            if not d: return None, [], ""
            return Flip(state_dict=d), [], "Ready."
        
        def p_reply(txt, flip, hist):
            reply, src = flip.interact(txt)
            hist.append((txt, reply))
            h = ""
            if src:
                if src.startswith("http"): h = f"<div style='text-align:center'><a href='{src}' target='_blank' style='color:#818cf8;'>Open Cloud Asset</a></div>"
                else: h = f"<img src='{src}' style='max-height:300px; margin:auto;'>"
            return flip, hist, h

        # --- WIRING ---
        # Note: We now output to grp_ingest, grp_script etc. but the functions return gr.update(visible=...)
        
        btn_new.click(start_new, [], [state, grp_ingest, grp_script, grp_pub, lib_html, drp_assets, txt_editor])
        btn_load_go.click(load_existing, [img_load], [state, grp_ingest, grp_script, grp_pub, lib_html, drp_assets])
        
        btn_process.click(process_batch, [files_in, chk_redo, state], [state, lbl_status, lib_html, drp_assets])
        
        drp_assets.change(load_details, [drp_assets, state], [txt_editor])
        btn_save_edit.click(save_details, [drp_assets, txt_editor, state], [state, lib_html, lbl_status])
        btn_delete.click(delete_asset, [drp_assets, state], [state, lib_html, drp_assets, lbl_status, txt_editor])
        
        # Navigation Buttons (Also using gr.update)
        btn_next.click(
            lambda: [gr.update(visible=False), gr.update(visible=True)], 
            [], 
            [grp_ingest, grp_script]
        )
        
        btn_compose.click(compose, [txt_intent, state], [state, script_editor])
        script_editor.change(save_manual_script, [script_editor, state], [state])
        
        btn_next_pub.click(
            lambda: [gr.update(visible=False), gr.update(visible=True)], 
            [], 
            [grp_script, grp_pub]
        )
        
        btn_pub.click(publish, [state], [img_pub])
        
        p_btn.click(p_start, [p_img], [state, p_chat, p_html])
        p_txt.submit(p_reply, [p_txt, state, p_chat], [state, p_chat, p_html])

    return app

if __name__ == "__main__":
    app = build_ui()
    app.launch()