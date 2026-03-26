"""
vueltai/core.py
=========================================================
Domain Objects.
Updated to include Project Metadata (Name, Curator, Description).
"""

from typing import Dict

class Asset:
    def __init__(self, data: Dict):
        self.id = data.get('id')
        self.storage = data.get('storage', {})
        self.name = self.storage.get('name', 'Unknown')
        self.pedagogical_meta = data.get('pedagogical_meta', '')
        self.text_content = data.get('text_content', '')

    def to_dict(self) -> Dict:
        return vars(self)

    def get_card_html(self) -> str:
        stype = self.storage.get('type')
        # Icons
        svg_doc = """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M14 2H6a2 2 0 0 0-2 2v16a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2V8z"></path><polyline points="14 2 14 8 20 8"></polyline></svg>"""
        svg_img = """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><rect x="3" y="3" width="18" height="18" rx="2" ry="2"></rect><circle cx="8.5" cy="8.5" r="1.5"></circle><polyline points="21 15 16 10 5 21"></polyline></svg>"""
        svg_cloud = """<svg width="24" height="24" viewBox="0 0 24 24" fill="none" stroke="#94a3b8" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M18 10h-1.26A8 8 0 1 0 9 20h9a5 5 0 0 0 0-10z"></path></svg>"""

        icon_svg = svg_doc
        type_label = "DOC"
        if "image" in self.storage.get('mime', ''): 
            icon_svg = svg_img
            type_label = "IMG"
        elif stype == "S3": 
            icon_svg = svg_cloud
            type_label = "CLOUD"
        
        desc = self.pedagogical_meta[:80] + "..." if self.pedagogical_meta else "Analyzing..."
        
        return f"""
        <div style="border:1px solid #475569; background:#1e293b; padding:12px; margin:6px; width:200px; display:inline-block; vertical-align:top; border-radius:6px; color:#e2e8f0; font-family:sans-serif; cursor:pointer;">
            <div style="display:flex; justify-content:space-between; align-items:center; margin-bottom:8px;">
                <div style="width:24px; height:24px;">{icon_svg}</div>
                <span style="font-size:10px; font-weight:bold; color:#64748b; border:1px solid #334155; padding:2px 6px; border-radius:4px;">{type_label}</span>
            </div>
            <div style="font-weight:600; font-size:12px; white-space:nowrap; overflow:hidden; text-overflow:ellipsis; margin-bottom:4px;">{self.name}</div>
            <div style="font-size:11px; color:#94a3b8; height:45px; overflow:hidden; line-height:1.4;">{desc}</div>
        </div>
        """

class Flip:
    """
    State Machine + Project Metadata.
    """
    def __init__(self, state_dict=None):
        if state_dict:
            self.mode = state_dict.get('mode', 'TEACHER')
            self.script = state_dict.get('script', [])
            self.library = {k: Asset(v) for k,v in state_dict.get('library', {}).items()}
            self.history = state_dict.get('history', [])
            self.pointer = state_dict.get('pointer', 0)
            self.pedagogical_index = state_dict.get('pedagogical_index', {})
            self.meta = state_dict.get('meta', {
                "title": "Untitled Project",
                "curator": "Unknown",
                "description": "No description provided."
            })
        else:
            self.mode = 'TEACHER'
            self.script = []
            self.library = {}
            self.history = []
            self.pointer = 0
            self.pedagogical_index = {}
            self.meta = {
                "title": "New Project",
                "curator": "Vueltai User",
                "description": "A new intelligent learning module."
            }

    @property
    def artifacts(self):
        """Alias for library — run_vueltai.py uses flip.artifacts."""
        return self.library

    @artifacts.setter
    def artifacts(self, value):
        self.library = value

    def serialize(self) -> Dict:
        return {
            "mode": self.mode,
            "script": self.script,
            "library": {k: v.to_dict() for k,v in self.library.items()},
            "history": self.history,
            "pointer": self.pointer,
            "pedagogical_index": self.pedagogical_index,
            "meta": self.meta,
        }
    
    def set_mode(self, m: str): 
        self.mode = m.upper()

    def revert(self): 
        self.mode = 'TEACHER'