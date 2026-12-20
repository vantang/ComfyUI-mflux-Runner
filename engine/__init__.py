"""Shared by ComfyUI and the isolated worker. No inference imports at startup."""

from .families import MODELS
from .registry import Registry
from .tasks import CACHE_BYTES

__all__ = ("CACHE_BYTES", "REGISTRY")
REGISTRY = Registry(MODELS)
