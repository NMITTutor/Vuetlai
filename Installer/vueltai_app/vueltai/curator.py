"""
vueltai/curator.py
=============================================================================
The Curator Agent
-----------------------------------------------------------------------------
Responsibilities:
1. Analyze Raw Artifacts using the AiModel.
2. Build the Pedagogical Index.
3. Collaborate with the Archivist to preserve the work.
=============================================================================
"""
import uuid
import os
import re
from typing import Dict
from .ai_model import AiModel
from .archivist import Archivist
from .domain import Flip, Artifact

class Curator:
    """
    The Pedagogical Expert.
    """
    def __init__(self):
        # The Curator works with the AI Model for intelligence
        self.brain = AiModel()
        # The Curator works with the Archivist for storage
        self.archivist = Archivist()

    def analyze_artifact(self, path: str) -> Dict:
        """
        Consults the AiModel to extract Pedagogical Intelligence from a file.
        Returns the Artifact Data dictionary.
        """
        filename = os.path.basename(path)
        artifact_id = str(uuid.uuid4())[:8]
        
        # 1. Structure the Physical Data
        data = {
            "id": artifact_id,
            "storage": {
                "name": filename,
                "path": path,
                "type": "LOCAL",
                # Simple MIME detection
                "mime": "image/png" if filename.lower().endswith(('.png','.jpg','.jpeg')) else "text/plain"
            },
            "pedagogical_intelligence": "",
            "raw_content": ""
        }

        # 2. Consult the AiModel
        system_instruction = (
            "You are an expert Educational Curator. "
            "Your task is to analyze assets and extract their pedagogical value."
        )
        
        user_prompt = (
            f"Artifact Name: {filename}\n"
            f"Artifact Type: {data['storage']['mime']}\n\n"
            "Task: Provide a brief instructional summary. "
            "Then, strictly list the specific Learning Outcomes supported by this artifact using numbered bullets."
        )

        print(f"[-] Curator: Asking AiModel to analyze '{filename}'...")
        
        # Real Inference Call
        analysis = self.brain.invoke(system_instruction, user_prompt)
        
        data['pedagogical_intelligence'] = analysis
        return data

    def organize_flip(self, flip: Flip, artifact: Artifact):
        """
        Updates the Flip's internal Index based on the new Artifact.
        Parses the text for 'Learning Outcomes'.
        """
        text = artifact.pedagogical_intelligence.lower()
        
        # Heuristic parsing for bullet points under "Learning Outcomes"
        if "learning outcomes" in text:
            # Take section after the phrase
            parts = text.split("learning outcomes")
            section = parts[1] if len(parts) > 1 else ""
            
            lines = section.split('\n')
            for line in lines:
                clean = line.strip()
                # Regex for bullets: 1. or - or *
                match = re.match(r'^(\d+\.|-|\*)\s+(.*)', clean)
                if match:
                    outcome = match.group(2).strip().strip(".:;")
                    
                    if len(outcome) > 5:
                        # Add to Index
                        if outcome not in flip.pedagogical_index:
                            flip.pedagogical_index[outcome] = []
                        
                        # Avoid duplicates
                        if artifact.id not in flip.pedagogical_index[outcome]:
                            flip.pedagogical_index[outcome].append(artifact.id)
                            print(f"    [+] Curator: Indexed '{outcome}' -> {artifact.name}")

    def preserve_work(self, flip: Flip, title: str, projects_dir: str = "projects") -> str:
        """
        Hand-off to the Archivist to save the Flip.
        """
        # Sanitize Title
        safe_title = "".join([c for c in title if c.isalnum()]) or "Untitled"
        path = os.path.join(projects_dir, f"{safe_title}.png")
        
        # Delegate to Archivist
        return self.archivist.save_flip(flip, path)
