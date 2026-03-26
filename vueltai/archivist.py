"""
vueltai/archivist.py
====================
Bridge module: provides the instance-method interface that run_vueltai.py expects.

  archivist = Archivist()
  archivist.save_flip(flip, path)
  archivist.retrieve_flip(path)
  archivist.list_flips()          # NEW — replaces directory scanning
  archivist.delete_flip(flip_id)
"""
from .storage import Archivist as _Archivist


class Archivist:
    def __init__(self, db_path: str = None):
        self._impl = _Archivist(db_path=db_path)

    def save_flip(self, flip, path: str = None):
        return self._impl.save_flip(flip, path)

    def retrieve_flip(self, path: str):
        return self._impl.retrieve_flip(path)

    def list_flips(self) -> list[dict]:
        """Return lightweight metadata for every Flip in the database."""
        return self._impl.list_flips()

    def delete_flip(self, flip_id: str) -> bool:
        return self._impl.delete_flip(flip_id)
