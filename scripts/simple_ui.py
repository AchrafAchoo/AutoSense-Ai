from getpass import getpass
import os
import secrets
import sys
from pathlib import Path

import uvicorn

_ROOT = Path(__file__).resolve().parents[1]
if str(_ROOT) not in sys.path:
    sys.path.insert(0, str(_ROOT))


def main() -> None:
    gemini_api_key = getpass("Gemini API key (input hidden): ").strip()
    if not gemini_api_key:
        raise SystemExit("A Gemini API key is required to start AutoSense.")
    os.environ["GEMINI_API_KEY"] = gemini_api_key
    if not os.environ.get("APP_SECRET_KEY"):
        os.environ["APP_SECRET_KEY"] = secrets.token_urlsafe(32)
    if not os.environ.get("APPROVAL_HMAC_SECRET"):
        os.environ["APPROVAL_HMAC_SECRET"] = secrets.token_urlsafe(32)
    uvicorn.run(
        "src.app.main:create_app",
        factory=True,
        host="127.0.0.1",
        port=8000,
    )


if __name__ == "__main__":
    main()
