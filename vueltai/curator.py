"""
vueltai/curator.py
==================
Curator agent: wraps AssetStore to provide the interface expected by run_vueltai.py.

  curator.analyze_artifact(path)       -> dict  (asset data)
  curator.organize_flip(flip, artifact)         (updates flip.pedagogical_index)
"""
from .storage import AssetStore


class Curator:
    def __init__(self):
        self.store = AssetStore()

    def analyze_artifact(self, path: str) -> dict:
        """Analyze a file and return an asset data dict."""
        return self.store.process_path(path, {}, force_redo=False)

    def organize_flip(self, flip, artifact) -> None:
        """
        Extract a learning outcome from the artifact's pedagogical meta
        and add it to flip.pedagogical_index  (outcome -> [artifact_id, ...]).
        """
        raw_meta = getattr(artifact, 'pedagogical_meta', '') or ''
        name = getattr(artifact, 'name', 'Unknown Asset')

        # Use first non-empty line of the AI analysis as the outcome label.
        outcome = name  # fallback
        for line in raw_meta.splitlines():
            line = line.strip().lstrip('#- ').strip()
            if len(line) > 5:
                outcome = line[:100]
                break

        if not isinstance(flip.pedagogical_index, dict):
            flip.pedagogical_index = {}

        bucket = flip.pedagogical_index.setdefault(outcome, [])
        if artifact.id and artifact.id not in bucket:
            bucket.append(artifact.id)
