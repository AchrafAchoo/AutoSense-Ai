import argparse
import getpass
import os
import sys
from pathlib import Path
from typing import Sequence

from src.config import Settings
from src.vlm.api import DEFAULT_GEMINI_MODEL, create_vlm_adapter

_SUPPORTED_EXTENSIONS = {".jpg", ".jpeg", ".png", ".webp"}
_PROMPT = (
    "Describe the visible dashboard warning light, its apparent color and shape, "
    "and any uncertainty. Do not claim a definitive mechanical diagnosis."
)


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Teste une analyse VLM réelle pour les images du tableau de bord."
    )
    parser.add_argument(
        "--directory",
        type=Path,
        help="Dossier contenant les images (par défaut : FIGURES_DIR).",
    )
    args = parser.parse_args(argv)

    if args.directory is not None:
        os.environ["FIGURES_DIR"] = str(args.directory.expanduser().resolve())
    settings = Settings()
    image_directory = settings.FIGURES_DIR.resolve()
    images = (
        sorted(
            path
            for path in image_directory.iterdir()
            if path.is_file() and path.suffix.lower() in _SUPPORTED_EXTENSIONS
        )
        if image_directory.is_dir()
        else []
    )
    if not images:
        print(f"No JPEG, PNG, or WebP images found in {image_directory}.", file=sys.stderr)
        return 1
    print(f"Provider: Gemini | Model: {settings.VLM_MODEL or DEFAULT_GEMINI_MODEL}")
    print(f"{len(images)} image(s) will be sent to Gemini:")
    for image in images:
        print(f"  - {image.name}")
    try:
        confirmation = input("Send these images to the provider? [y/N] ").strip().lower()
    except EOFError:
        confirmation = ""
    if confirmation not in {"y", "yes"}:
        print("Cancelled; no images were sent.")
        return 0

    injected_gemini_key = False
    failures = 0
    try:
        if not os.getenv("GEMINI_API_KEY", "").strip():
            api_key = getpass.getpass("Gemini API key (input hidden): ")
            if not api_key.strip():
                print("No API key entered; no images were sent.", file=sys.stderr)
                return 1
            os.environ["GEMINI_API_KEY"] = api_key
            injected_gemini_key = True
        adapter = create_vlm_adapter(settings)
        for image in images:
            try:
                description = adapter.generate(image, _PROMPT)
            except (RuntimeError, ValueError, OSError) as exc:
                failures += 1
                print(f"\n[{image.name}] ERROR: {exc}", file=sys.stderr)
                continue
            print(f"\n[{image.name}]\n{description}")
    finally:
        if injected_gemini_key:
            os.environ.pop("GEMINI_API_KEY", None)
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
