"""Interfaces locales pour l'analyse visuelle."""

from src.vlm.clip import embed_image, embed_images
from src.vlm.api import (
    GeminiVLMAdapter,
    VisionModel,
    create_vlm_adapter,
)
from src.vlm.qwen import Qwen2_5VLAdapter

__all__ = [
    "GeminiVLMAdapter",
    "Qwen2_5VLAdapter",
    "VisionModel",
    "create_vlm_adapter",
    "embed_image",
    "embed_images",
]