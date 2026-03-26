"""
vueltai/domain.py
=================
Bridge module: canonical exports are Flip and Asset.

The name 'Artifact' is deprecated — use 'Asset' in all new code.
The alias is kept temporarily so older imports don't break.
"""
from .core import Flip, Asset

# DEPRECATED — use Asset directly
Artifact = Asset
