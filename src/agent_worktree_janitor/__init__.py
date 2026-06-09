"""Safe cleanup plan generator for AI-agent workspaces."""

from .planner import build_cleanup_plan

__version__ = "0.3.0"

__all__ = ["__version__", "build_cleanup_plan"]
