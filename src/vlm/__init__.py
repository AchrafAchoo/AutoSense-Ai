"""Interfaces locales pour l'analyse visuelle."""

from src.vlm.clip import embed_image, embed_images
from src.vlm.qwen import Qwen2_5VLAdapter

__all__ = ["Qwen2_5VLAdapter", "embed_image", "embed_images"]