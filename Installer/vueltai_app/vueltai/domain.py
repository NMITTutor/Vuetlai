"""
vueltai/domain.py
=============================================================================
Domain Model
-----------------------------------------------------------------------------
Definitions aligned with Vueltai Architecture:
- Artifact: A raw resource wrapped with AI-generated Pedagogical Intelligence.
- Flip: The portable lesson container holding the Library and Index.
=============================================================================
"""
from typing import Dict, Any

class Artifact:
    """
    A raw content unit (Image, Document) wrapped in Pedagogical Intelligence.
    """
    def __init__(self, data: Dict[str, Any]):
        self.id = data.get('id')
        
        # Physical Storage Data
        self.storage = data.get('storage', {})
        self.name = self.storage.get('name', 'Unknown Artifact')
        
        # The AI-Generated Layer (Analysis & Learning Outcomes)
        self.pedagogical_intelligence = data.get('pedagogical_intelligence', '')
        
        # Raw text content (for text files)
        self.raw_content = data.get('raw_content', '')

    def to_dict(self) -> Dict[str, Any]:
        """Serializes the Artifact for storage."""
        return vars(self)

    def get_card_html(self) -> str:
        """Visual representation for the Studio UI."""
        desc = self.pedagogical_intelligence[:100] + "..." if self.pedagogical_intelligence else "Awaiting Curation..."
        
        mime = self.storage.get('mime', '')
        if "image" in mime:
            icon = "🖼️ IMG"
            bg_col = "#064e3b" # Dark Green
        else:
            icon = "📄 DOC"
            bg_col = "#1e3a8a" # Dark Blue
        
        return f"""
        <div style="border:1px solid #334155; background:#1e293b; padding:12px; width:220px; border-radius:8px; color:#e2e8f0; display:flex; flex-direction:column; gap:5px; margin:5px;">
            <div style="font-weight:bold; font-size:12px; color:#cbd5e1; background:{bg_col}; padding:2px 6px; border-radius:4px; align-self:flex-start;">{icon}</div>
            <div style="font-weight:bold; font-size:13px; margin-top:4px;">{self.name}</div>
            <div style="font-size:11px; color:#94a3b8; line-height:1.4;">{desc}</div>
        </div>
        """

class Flip:
    """
    The 'Flip' State Machine.
    Acts as the container for the curated lesson.
    """
    def __init__(self, state_dict: Dict = None):
        if state_dict:
            # Rehydrate from JSON
            self.meta = state_dict.get('meta', {"title": "New Flip", "curator": "AI", "description": ""})
            self.artifacts = {k: Artifact(v) for k,v in state_dict.get('artifacts', {}).items()}
            self.pedagogical_index = state_dict.get('pedagogical_index', {}) 
        else:
            # Initialize New
            self.meta = {"title": "New Flip", "curator": "AI", "description": ""}
            self.artifacts = {}
            self.pedagogical_index = {} 

    def serialize(self) -> Dict[str, Any]:
        """Prepares the state for the Archivist."""
        return {
            "meta": self.meta,
            "artifacts": {k: v.to_dict() for k,v in self.artifacts.items()},
            "pedagogical_index": self.pedagogical_index
        }
