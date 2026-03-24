"""
vueltai/choreographer.py
=============================================================================
The Choreographer Agent
-----------------------------------------------------------------------------
Responsibilities:
1. Orchestrate the learning experience.
2. Retrieve Artifacts via the Index.
3. Generate dialogue using the AiModel.
=============================================================================
"""
from .ai_model import AiModel
from .domain import Flip

class Choreographer:
    """
    The Runtime Conductor.
    """
    def __init__(self):
        self.brain = AiModel()

    def interact(self, text: str, flip: Flip):
        """
        Orchestrates the response to the learner.
        Returns: (response_text, visual_artifact_path)
        """
        user_query = text.lower()
        artifacts = flip.artifacts
        index = getattr(flip, 'pedagogical_index', {})
        
        selected_artifact_path = None
        
        # --- PHASE 1: INDEX LOOKUP ---
        # Consult the Pedagogical Index for matches
        for outcome, ids in index.items():
            # Check for semantic overlap (simple containment)
            if outcome.lower() in user_query or user_query in outcome.lower():
                target_id = ids[0]
                if target_id in artifacts:
                    art = artifacts[target_id]
                    # Prefer Visual Artifacts for display
                    if "image" in art.storage.get('mime', ''):
                        selected_artifact_path = art.storage.get('path')
                        print(f"[-] Choreographer: Index Match '{outcome}'")
                        break
        
        # --- PHASE 2: FALLBACK SEARCH ---
        # If no index hit, scan metadata keywords
        if not selected_artifact_path and artifacts:
            best_score = 0
            keywords = [w for w in user_query.split() if len(w) > 3]
            
            for art in artifacts.values():
                if "image" not in art.storage.get('mime', ''): continue
                
                meta = art.pedagogical_intelligence.lower()
                score = 0
                for w in keywords:
                    if w in meta: score += 10
                
                if score > best_score:
                    best_score = score
                    selected_artifact_path = art.storage.get('path')

        # --- PHASE 3: DIALOGUE GENERATION ---
        lesson_title = flip.meta.get('title', 'Lesson')
        system = f"You are the Choreographer for the '{lesson_title}' Flip. Guide the learner based on the available artifacts."
        
        prompt = f"Learner: {text}\n"
        
        if selected_artifact_path:
            # Retrieve the description to give the AI context
            desc = "Visual Artifact"
            for a in artifacts.values():
                if a.storage.get('path') == selected_artifact_path:
                    desc = a.pedagogical_intelligence
                    break
                    
            prompt += f"[System: I have automatically displayed a visual artifact. Description: {desc}. Use this to explain.]"

        response = self.brain.invoke(system, prompt)
        
        return response, selected_artifact_path
