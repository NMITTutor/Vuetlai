"""
vueltai/archivist.py
=============================================================================
The Archivist Agent
-----------------------------------------------------------------------------
Responsibilities:
1. Persisting the Flip state to disk (Serialization).
2. Retrieving Flip states from disk (Deserialization).
3. Managing the physical 'Project' files (.png + .json).
=============================================================================
"""
import json
import os
from .domain import Flip

class Archivist:
    """
    The Keeper of Records.
    """
    def save_flip(self, flip: Flip, path: str) -> str:
        """
        Serializes the Flip and saves it to the specified path.
        Returns the path saved.
        """
        data = flip.serialize()
        
        # Save Metadata Sidecar (The Brain)
        json_path = path + ".json"
        with open(json_path, "w") as f:
            json.dump(data, f, indent=2)
            
        # Create Physical Marker (The Body) if needed
        if not os.path.exists(path):
            with open(path, "wb") as f:
                # Valid PNG Signature (Minimal)
                f.write(b'\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01\x08\x06\x00\x00\x00\x1f\x15\xc4\x89\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82')
        
        return path

    def retrieve_flip(self, path: str) -> dict:
        """
        Loads the raw data for a Flip.
        Returns the dictionary state or None.
        """
        json_path = path + ".json"
        if os.path.exists(json_path):
            try:
                with open(json_path, "r") as f:
                    return json.load(f)
            except json.JSONDecodeError:
                print(f"[Archivist] Error decoding {json_path}")
                return None
        return None
