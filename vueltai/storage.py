"""
vueltai/storage.py
=========================================================
Infrastructure Layer: File System, S3, and PNG Persistence.
"""
import boto3
import uuid
import base64
import os
import zipfile
import json
import logging
from PIL import Image, PngImagePlugin
from botocore.exceptions import ClientError
from .ai import DeepAnalyzer, TextExtractor

logger = logging.getLogger("Vueltai")

def flatten_uploads(file_objs) -> list:
    if not file_objs: return []
    flat_paths = []
    for f_obj in file_objs:
        path = f_obj.name
        filename = os.path.basename(path)
        if filename.startswith(".") or filename == "__MACOSX": continue
        if filename.lower().endswith('.zip'):
            try:
                extract_dir = os.path.join(os.path.dirname(path), f"unzip_{uuid.uuid4()}")
                with zipfile.ZipFile(path, 'r') as z: z.extractall(extract_dir)
                for root, _, files in os.walk(extract_dir):
                    for name in files:
                        if not name.startswith((".", "__")): flat_paths.append(os.path.join(root, name))
            except: pass
        elif os.path.isdir(path):
            for root, _, files in os.walk(path):
                for name in files:
                    if not name.startswith((".", "__")): flat_paths.append(os.path.join(root, name))
        else:
            flat_paths.append(path)
    return flat_paths

class AssetStore:
    EMBED_LIMIT = 2 * 1024 * 1024 
    def __init__(self, bucket_prefix="vueltai-assets"):
        self.s3 = boto3.client('s3')
        self.sts = boto3.client('sts')
        self.bucket = None; self.region = None
        self.analyzer = DeepAnalyzer()
        try:
            caller = self.sts.get_caller_identity()
            self.region = self.s3.meta.region_name
            self.bucket = f"{bucket_prefix}-{caller['Account']}-{self.region}"
            self._ensure_bucket()
        except: pass

    def _ensure_bucket(self):
        try: self.s3.head_bucket(Bucket=self.bucket)
        except ClientError:
            cfg = {'LocationConstraint': self.region} if self.region != 'us-east-1' else {}
            self.s3.create_bucket(Bucket=self.bucket, CreateBucketConfiguration=cfg)

    def process_path(self, file_path: str, current_library: dict, force_redo: bool) -> dict:
        try:
            if os.path.isdir(file_path): return {"error": "Skipped directory"}
            orig_name = os.path.basename(file_path)
            existing_id = None
            for uid, asset in current_library.items():
                if asset.name == orig_name:
                    existing_id = uid
                    break
            if existing_id and not force_redo:
                return {"status": "SKIPPED", "name": orig_name, "id": existing_id}

            file_size = os.path.getsize(file_path)
            ext = orig_name.split('.')[-1].lower()
            text_context = TextExtractor.extract(file_path, ext)
            img_bytes = None
            if ext in ['png', 'jpg', 'jpeg', 'gif', 'webp']:
                with open(file_path, "rb") as f: img_bytes = f.read()
            
            analysis_result = self.analyzer.analyze(orig_name, text_context, img_bytes)
            
            storage_meta = {}
            if file_size < self.EMBED_LIMIT and (img_bytes or text_context):
                with open(file_path, "rb") as f: b64 = base64.b64encode(f.read()).decode('utf-8')
                mime = f"image/{ext}" if img_bytes else "text/plain"
                storage_meta = {"type": "EMBEDDED", "mime": mime, "data": b64, "name": orig_name}
            elif self.bucket:
                object_key = f"assets/{uuid.uuid4()}_{orig_name}"
                self.s3.upload_file(file_path, self.bucket, object_key)
                url = f"https://{self.bucket}.s3.{self.region}.amazonaws.com/{object_key}"
                storage_meta = {"type": "S3", "url": url, "name": orig_name}
            else: return {"error": "File too large/No Cloud"}

            final_id = existing_id if existing_id else str(uuid.uuid4())[:8]
            return {"id": final_id, "storage": storage_meta, "text_content": text_context, "pedagogical_meta": analysis_result, "status": "UPDATED"}
        except Exception as e: return {"error": str(e)}

class Archivist:
    KEY = "VUELTAI_DATA"
    @staticmethod
    def save(flip, path="vueltai.png"):
        try:
            data = json.dumps(flip.serialize())
            color = (67, 56, 202) if flip.mode == "TEACHER" else (6, 78, 59)
            img = Image.new('RGB', (800, 400), color=color)
            meta = PngImagePlugin.PngInfo(); meta.add_text(Archivist.KEY, data)
            img.save(path, "PNG", pnginfo=meta); return path
        except: return None
    @staticmethod
    def load(path):
        try:
            img = Image.open(path); img.load()
            if not hasattr(img, 'text') or Archivist.KEY not in img.text: return None
            return json.loads(img.text.get(Archivist.KEY))
        except: return None