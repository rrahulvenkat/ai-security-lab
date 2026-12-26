"""The model wrapper now lives in labkit, so every project can share it.

Kept as a re-export so this project's imports (`from .model import ...`)
still work unchanged.
"""

from labkit.model import MODEL_ID, ClaudeModel, Effort, Model, Reply

__all__ = ["MODEL_ID", "ClaudeModel", "Effort", "Model", "Reply"]
