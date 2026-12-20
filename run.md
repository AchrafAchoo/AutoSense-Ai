## AutoSense web interface

The responsive HTML/CSS/JavaScript interface is served by the FastAPI application.
It includes photo analysis, document questions, vehicle history, partner garages,
and manager-approved work orders. The Gemini key stays in the server environment;
it is never entered into or stored by the browser. Build the local index once if needed:

```bash
python -m scripts.index_corpus
```

Set `APP_SECRET_KEY`, `APPROVAL_HMAC_SECRET`, and `GEMINI_API_KEY` in the server
environment, provision at least one user, then launch the application:

```bash
python -m scripts.simple_ui
```

Open `http://127.0.0.1:8000` and sign in with the provisioned account.
The image and retrieved document passages are sent to Gemini. Use only
authorized photos and documents.

## FastAPI terminal setup

1. Set the server secrets
In the terminal you’ll use to run the app:

```bash
export APP_SECRET_KEY="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
export APPROVAL_HMAC_SECRET="$(python -c 'import secrets; print(secrets.token_urlsafe(32))')"
read -s -p "Gemini API key: " GEMINI_API_KEY; echo; export GEMINI_API_KEY

```

2. Build the local RAG index
```bash
python - <<'PY'
import csv
from pathlib import Path

from src.ingestion.pdf_extract import extract_pdf
from src.ingestion.schemas import DocumentMeta
from src.rag.index import build_index

chunks = []
with Path("docs/corpus.csv").open(encoding="utf-8", newline="") as file:
    for row in csv.DictReader(file):
        row["groupes_acces"] = [
            group.strip() for group in row["groupes_acces"].split(";") if group.strip()
        ]
        meta = DocumentMeta.model_validate(row)
        pdf_path = Path(meta.source)
        chunks.extend(
            chunk
            for chunk in extract_pdf(pdf_path, meta)
            if chunk.type_element == "text" and chunk.text.strip()
        )

build_index(chunks)
print(f"Indexed {len(chunks)} text passages.")
PY
```


3. Create a test account and start the API
```bash
python - <<'PY'
from getpass import getpass

from src.app.auth import AuthStore
from src.config import Settings

username = input("Test username: ").strip()
password = getpass("Password (at least 12 characters): ")
if password != getpass("Confirm password: "):
    raise SystemExit("Passwords did not match.")

AuthStore(Settings().DB_PATH).add_user(username, password, ["tous"])
print("Test user created.")
PY
```


in same terminal

```bash
python -m src.app
```



4. Send a photo through the complete flow

```bash
python - <<'PY'
import getpass
import json
import mimetypes
from pathlib import Path
from urllib.parse import urlencode
from urllib.request import Request, urlopen

base = "http://127.0.0.1:8000"
image_path = Path(input("Image path: ").strip())
username = input("Username: ").strip()
password = getpass.getpass("Password: ")
prompt = input("Question about the warning light: ").strip()

login = Request(
    f"{base}/auth/login",
    data=json.dumps({"username": username, "password": password}).encode(),
    headers={"Content-Type": "application/json"},
)
with urlopen(login) as response:
    token = json.load(response)["access_token"]

content_type = mimetypes.guess_type(image_path.name)[0]
if content_type not in {"image/jpeg", "image/png", "image/webp"}:
    raise SystemExit("Choose a JPEG, PNG, or WebP image.")

request = Request(
    f"{base}/vision/analyze?{urlencode({'prompt': prompt})}",
    data=image_path.read_bytes(),
    headers={
        "Authorization": f"Bearer {token}",
        "Content-Type": content_type,
    },
)
with urlopen(request) as response:
    print(json.dumps(json.load(response), ensure_ascii=False, indent=2))
PY
```

python -m scripts.index_corpus

```bash
python -m scripts.check_pipeline data/figures/** \
  --question "What does this warning light mean?"
```



Try one question per photo, and only use the example matching the light you’re asking about. These match the repository’s fictional demo documents:

Amber engine light: “Que signifie le voyant moteur ambre s’il reste allumé, et que recommande la documentation ?” (engine-light sheet)

Red oil-pressure light: “Le voyant de pression d’huile est rouge. Puis-je continuer à rouler ?” (oil-pressure sheet)

Battery light: “Le voyant de batterie est allumé. Que recommande la documentation ?” (battery sheet)

Red brake light: “Le voyant de frein reste rouge et la pédale paraît différente. Que devrais-je faire ?” (brake-warning sheet)

If the photo shows several lights, add “Je parle uniquement du voyant [color] en forme de [symbol]” and crop the image around it if you can. These are demo documents, not real vehicle manuals, so their answers are only useful for checking the prototype’s behavior.