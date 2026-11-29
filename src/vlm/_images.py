from pathlib import Path

from src.config import Settings


def resolve_image_path(image_path: str | Path) -> Path:
    """Vérifie qu'une image appartient au répertoire autorisé."""
    root = Settings().FIGURES_DIR.resolve()
    path = Path(image_path).expanduser().resolve(strict=True)
    if not path.is_file() or not path.is_relative_to(root):
        raise ValueError("L'image doit être un fichier du répertoire des figures.")
    return path
