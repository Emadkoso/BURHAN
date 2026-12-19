"""Native adapters for the neutral head-to-head scenario contract.

Imports are lazy: importing this package never imports a competitor SDK or model runtime.
"""
from .ghost import GhostAdapter
from .burhan import BurhanAdapter
from .thespis import ThespisAdapter

__all__ = ["GhostAdapter", "BurhanAdapter", "ThespisAdapter"]
