"""
vueltai/storage.py
=========================================================
Infrastructure Layer: File Processing, S3, and SQLite Persistence.

v12.0 — Replaces PNG steganography with SQLite.
- Assets stored individually (not monolithic JSON blob).
- Binary data stored as BLOBs (no base64 inflation in DB).
- Legacy PNG import preserved for migration.
- S3 cloud tier unchanged.
=========================================================
"""
import boto3
import uuid
import base64
import os
import sqlite3
import zipfile
import json
import logging
from botocore.exceptions import ClientError
from .ai import DeepAnalyzer, TextExtractor

logger = logging.getLogger("Vueltai")

# ---------------------------------------------------------------------------
# Default database path — lives alongside run_vueltai.py
# ---------------------------------------------------------------------------
DB_PATH = os.environ.get("VUELTAI_DB", "vueltai.db")


# ===========================================================================
# Upload Utilities
# ===========================================================================

def flatten_uploads(file_objs) -> list:
    if not file_objs:
        return []
    flat_paths = []
    for f_obj in file_objs:
        path = f_obj.name
        filename = os.path.basename(path)
        if filename.startswith(".") or filename == "__MACOSX":
            continue
        if filename.lower().endswith('.zip'):
            try:
                extract_dir = os.path.join(os.path.dirname(path), f"unzip_{uuid.uuid4()}")
                with zipfile.ZipFile(path, 'r') as z:
                    z.extractall(extract_dir)
                for root, _, files in os.walk(extract_dir):
                    for name in files:
                        if not name.startswith((".", "__")):
                            flat_paths.append(os.path.join(root, name))
            except Exception:
                pass
        elif os.path.isdir(path):
            for root, _, files in os.walk(path):
                for name in files:
                    if not name.startswith((".", "__")):
                        flat_paths.append(os.path.join(root, name))
        else:
            flat_paths.append(path)
    return flat_paths


# ===========================================================================
# Asset Processing (unchanged — analyses files, decides embed vs S3)
# ===========================================================================

class AssetStore:
    EMBED_LIMIT = 2 * 1024 * 1024  # 2 MB

    def __init__(self, bucket_prefix="vueltai-assets"):
        self.s3 = boto3.client('s3')
        self.sts = boto3.client('sts')
        self.bucket = None
        self.region = None
        self.analyzer = DeepAnalyzer()
        try:
            caller = self.sts.get_caller_identity()
            self.region = self.s3.meta.region_name
            self.bucket = f"{bucket_prefix}-{caller['Account']}-{self.region}"
            self._ensure_bucket()
        except Exception:
            pass

    def _ensure_bucket(self):
        try:
            self.s3.head_bucket(Bucket=self.bucket)
        except ClientError:
            cfg = {'LocationConstraint': self.region} if self.region != 'us-east-1' else {}
            self.s3.create_bucket(Bucket=self.bucket, CreateBucketConfiguration=cfg)

    def process_path(self, file_path: str, current_library: dict, force_redo: bool) -> dict:
        try:
            if os.path.isdir(file_path):
                return {"error": "Skipped directory"}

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
                with open(file_path, "rb") as f:
                    img_bytes = f.read()

            analysis_result = self.analyzer.analyze(orig_name, text_context, img_bytes)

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
                return {"error": "File too large and no cloud bucket configured."}

            final_id = existing_id if existing_id else str(uuid.uuid4())[:8]
            return {
                "id": final_id,
                "storage": storage_meta,
                "text_content": text_context,
                "pedagogical_meta": analysis_result,
                "status": "UPDATED",
            }
        except Exception as e:
            return {"error": str(e)}


# ===========================================================================
# Archivist — SQLite persistence (replaces PNG steganography)
# ===========================================================================

class Archivist:
    """
    Persists Flips and their Assets to a local SQLite database.

    Design goals
    ------------
    - Each Asset is a separate row → adding one file does NOT rewrite the
      entire Flip.
    - Binary data (images, docs) stored as BLOBs → no base64 inflation
      inside the database.
    - Legacy PNG files produced by the old Archivist can still be *read*
      for one-time migration (see `_try_legacy_png`).
    """

    PNG_KEY = "VUELTAI_DATA"  # legacy PNG metadata key

    def __init__(self, db_path: str = None):
        self.db_path = db_path or DB_PATH
        self._init_db()

    # ------------------------------------------------------------------
    # Schema
    # ------------------------------------------------------------------
    def _init_db(self):
        with sqlite3.connect(self.db_path) as conn:
            conn.executescript("""
                CREATE TABLE IF NOT EXISTS flips (
                    id          TEXT PRIMARY KEY,
                    title       TEXT NOT NULL DEFAULT '',
                    curator     TEXT NOT NULL DEFAULT '',
                    description TEXT NOT NULL DEFAULT '',
                    mode        TEXT NOT NULL DEFAULT 'TEACHER',
                    script      TEXT NOT NULL DEFAULT '[]',
                    history     TEXT NOT NULL DEFAULT '[]',
                    pedagogical_index TEXT NOT NULL DEFAULT '{}',
                    created_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at  TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS assets (
                    id               TEXT PRIMARY KEY,
                    flip_id          TEXT NOT NULL,
                    name             TEXT NOT NULL DEFAULT '',
                    storage_type     TEXT NOT NULL DEFAULT 'EMBEDDED',
                    mime             TEXT NOT NULL DEFAULT '',
                    s3_url           TEXT,
                    pedagogical_meta TEXT NOT NULL DEFAULT '',
                    text_content     TEXT NOT NULL DEFAULT '',
                    binary_data      BLOB,
                    created_at       TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (flip_id) REFERENCES flips(id) ON DELETE CASCADE
                );

                CREATE INDEX IF NOT EXISTS idx_assets_flip
                    ON assets(flip_id);
            """)

    # ------------------------------------------------------------------
    # Public API — used via the archivist bridge or directly
    # ------------------------------------------------------------------

    def save_flip(self, flip, path: str = None) -> str:
        """
        Save a Flip (and all its Assets) to SQLite.

        `path` is kept in the signature for backward compatibility with
        run_vueltai.py which passes paths like "projects/AlphaSafety.png".
        We derive the flip ID from the filename stem.
        """
        flip_id = self._path_to_id(path)

        with sqlite3.connect(self.db_path) as conn:
            meta = flip.meta or {}
            conn.execute("""
                INSERT OR REPLACE INTO flips
                    (id, title, curator, description, mode, script,
                     history, pedagogical_index, updated_at)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, CURRENT_TIMESTAMP)
            """, (
                flip_id,
                meta.get('title', ''),
                meta.get('curator', ''),
                meta.get('description', ''),
                flip.mode,
                json.dumps(flip.script),
                json.dumps(flip.history),
                json.dumps(getattr(flip, 'pedagogical_index', {})),
            ))

            # Upsert each asset individually
            for asset_id, asset in flip.library.items():
                storage = getattr(asset, 'storage', {}) or {}
                binary = None
                s3_url = None
                mime = storage.get('mime', '')

                if storage.get('type') == 'EMBEDDED' and storage.get('data'):
                    try:
                        binary = base64.b64decode(storage['data'])
                    except Exception:
                        binary = None
                elif storage.get('type') == 'S3':
                    s3_url = storage.get('url', '')

                conn.execute("""
                    INSERT OR REPLACE INTO assets
                        (id, flip_id, name, storage_type, mime, s3_url,
                         pedagogical_meta, text_content, binary_data)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    asset_id,
                    flip_id,
                    getattr(asset, 'name', ''),
                    storage.get('type', 'EMBEDDED'),
                    mime,
                    s3_url,
                    getattr(asset, 'pedagogical_meta', ''),
                    getattr(asset, 'text_content', ''),
                    binary,
                ))

            conn.commit()

        return path or flip_id

    def retrieve_flip(self, path: str) -> dict | None:
        """
        Load a Flip from SQLite.  Returns the same dict shape that
        core.Flip(state_dict=...) expects, or None if not found.

        Falls back to legacy PNG if the ID doesn't exist in the database.
        """
        flip_id = self._path_to_id(path)

        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            row = conn.execute(
                "SELECT * FROM flips WHERE id = ?", (flip_id,)
            ).fetchone()

            if not row:
                # Try legacy PNG migration
                return self._try_legacy_png(path)

            # Reconstruct library from asset rows
            asset_rows = conn.execute(
                "SELECT * FROM assets WHERE flip_id = ?", (flip_id,)
            ).fetchall()

        library = {}
        for a in asset_rows:
            storage = {
                "type": a["storage_type"],
                "mime": a["mime"],
                "name": a["name"],
            }
            if a["storage_type"] == "S3" and a["s3_url"]:
                storage["url"] = a["s3_url"]
            elif a["binary_data"] is not None:
                storage["data"] = base64.b64encode(a["binary_data"]).decode("utf-8")

            library[a["id"]] = {
                "id": a["id"],
                "storage": storage,
                "pedagogical_meta": a["pedagogical_meta"],
                "text_content": a["text_content"],
            }

        return {
            "mode": row["mode"],
            "script": json.loads(row["script"]),
            "library": library,
            "history": json.loads(row["history"]),
            "pointer": 0,
            "pedagogical_index": json.loads(row["pedagogical_index"]),
            "meta": {
                "title": row["title"],
                "curator": row["curator"],
                "description": row["description"],
            },
        }

    def list_flips(self) -> list[dict]:
        """
        Return lightweight metadata for every Flip in the database.
        Each item has: id, title, curator, description, pedagogical_index,
        asset_count.
        """
        with sqlite3.connect(self.db_path) as conn:
            conn.row_factory = sqlite3.Row
            rows = conn.execute("""
                SELECT f.id, f.title, f.curator, f.description,
                       f.pedagogical_index,
                       COUNT(a.id) AS asset_count
                FROM flips f
                LEFT JOIN assets a ON a.flip_id = f.id
                GROUP BY f.id
                ORDER BY f.updated_at DESC
            """).fetchall()

        return [
            {
                "id": r["id"],
                "title": r["title"],
                "curator": r["curator"],
                "description": r["description"],
                "pedagogical_index": json.loads(r["pedagogical_index"]),
                "asset_count": r["asset_count"],
            }
            for r in rows
        ]

    def delete_flip(self, flip_id: str) -> bool:
        """Remove a Flip and all its Assets."""
        with sqlite3.connect(self.db_path) as conn:
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("DELETE FROM flips WHERE id = ?", (flip_id,))
            conn.commit()
        return True

    # ------------------------------------------------------------------
    # Legacy PNG support (read-only, for migration)
    # ------------------------------------------------------------------

    @staticmethod
    def _try_legacy_png(path: str) -> dict | None:
        """Attempt to read a Flip from the old PNG steganographic format."""
        if not path or not os.path.isfile(path):
            return None
        try:
            from PIL import Image
            img = Image.open(path)
            img.load()
            if hasattr(img, 'text') and Archivist.PNG_KEY in img.text:
                return json.loads(img.text.get(Archivist.PNG_KEY))
        except Exception:
            pass
        return None

    # ------------------------------------------------------------------
    # Static convenience aliases (backward compat with old code paths)
    # ------------------------------------------------------------------

    @staticmethod
    def save(flip, path="vueltai.db"):
        """Static shortcut — creates a temporary Archivist instance."""
        return Archivist().save_flip(flip, path)

    @staticmethod
    def load(path):
        """Static shortcut — creates a temporary Archivist instance."""
        return Archivist().retrieve_flip(path)

    # ------------------------------------------------------------------
    # Internals
    # ------------------------------------------------------------------

    @staticmethod
    def _path_to_id(path: str) -> str:
        """Derive a stable flip ID from a file path like 'projects/AlphaSafety.png'."""
        if not path:
            return "default"
        return os.path.splitext(os.path.basename(path))[0]
