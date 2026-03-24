"""
vueltai/ai.py
=========================================================
Intelligence Layer: Text Extraction and AI Analysis.
"""
import boto3
import json
import logging
from typing import Dict, List, Tuple

logger = logging.getLogger("Vueltai")

class TextExtractor:
    @staticmethod
    def extract(path: str, ext: str) -> str:
        try:
            if ext in ['txt', 'md', 'py', 'js', 'html', 'json', 'csv', 'yaml', 'sql']:
                with open(path, 'r', encoding='utf-8', errors='ignore') as f:
                    return f.read()[:15000]
            elif ext == 'pdf':
                try:
                    import pypdf
                    reader = pypdf.PdfReader(path)
                    text = ""
                    for page in reader.pages: text += page.extract_text() + "\n"
                    return text[:15000]
                except ImportError: return "[System: Install pypdf]"
            elif ext == 'docx':
                try:
                    import docx
                    doc = docx.Document(path)
                    return "\n".join([p.text for p in doc.paragraphs])[:15000]
                except ImportError: return "[System: Install python-docx]"
            return "" 
        except Exception as e:
            return f"[Extraction Error: {str(e)}]"

class DeepAnalyzer:
    def __init__(self):
        self.client = boto3.client("bedrock-runtime", region_name="us-east-1")
        self.model_id = "amazon.nova-lite-v1:0"

    def analyze(self, filename: str, text_content: str = None, image_bytes: bytes = None) -> str:
        content_block = []
        if text_content:
            content_block.append({"text": f"DOCUMENT CONTENT ({filename}):\n{text_content[:5000]}\n"})
        if image_bytes:
            ext = filename.split('.')[-1].lower()
            if ext in ['jpg', 'jpeg', 'png', 'gif', 'webp']:
                content_block.append({"image": {"format": "jpeg" if ext=='jpg' else ext, "source": {"bytes": image_bytes}}})
        
        prompt = (f"Asset: {filename}\nTASK: Analyze for vocational training.\n"
                  "1. Description: What is it?\n2. Learning Outcomes: Key takeaways.\nConcise text.")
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

class Choreographer:
    def __init__(self):
        self.client = boto3.client("bedrock-runtime", region_name="us-east-1")
    
    def compose(self, intent: str, library: Dict) -> list:
        if not library: return []
        ctx = "\n".join([f"ID: {a.id} | Name: {a.name} | Analysis: {a.pedagogical_meta}" for a in library.values()])
        prompt = [{"text": f"Intent: {intent}\nAssets: {ctx}\nFormat: JSON List of steps."}]
        try:
            r = self.client.converse(modelId="amazon.nova-lite-v1:0", messages=[{"role":"user", "content":prompt}])
            clean = r['output']['message']['content'][0]['text'].replace("```json","").replace("```","").strip()
            return json.loads(clean)
        except: return []

    def interact(self, user_in, flip) -> Tuple[str, str]:
        if flip.pointer >= len(flip.script): return "End of Lesson.", None
        step = flip.script[flip.pointer]
        asset = flip.library.get(step['asset_id'])
        
        sys = [{"text": f"PERSONA: {step['actor_name']} ({step['role']}). INSTRUCTION: {step['instruction']}\nKNOWLEDGE: {asset.pedagogical_meta}\nSOURCE: {asset.text_content[:2000]}"}]
        try:
            r = self.client.converse(
                modelId="amazon.nova-lite-v1:0", 
                messages=[{"role":"user", "content":[{"text": user_in}]}], 
                system=sys
            )
            reply = r['output']['message']['content'][0]['text']
        except: reply = "Connection Error."
        
        flip.history.append({"role":"user", "txt":user_in})
        flip.history.append({"role":"assistant", "txt":reply})
        
        src = None
        if asset.storage.get('type') == 'EMBEDDED': src = f"data:{asset.storage['mime']};base64,{asset.storage['data']}"
        elif asset.storage.get('type') == 'S3': src = asset.storage['url']
        return reply, src