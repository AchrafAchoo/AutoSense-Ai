# Run AutoSense

The FastAPI application serves the web interface for photo analysis, document
questions, vehicle history, partner garages, and manager-approved work orders.
Use the Python files below from VS Code's **Run Python File** action instead of
copying setup code into a terminal.

## 1. Build the local document index

If the local Qdrant index has not been built yet, open
[`scripts/index_corpus.py`](scripts/index_corpus.py) and select **Run Python
File**. Confirm the prompt to index the text passages from the local PDFs.
Re-run this script whenever the corpus changes.

## 2. Start FastAPI

Open [`scripts/simple_ui.py`](scripts/simple_ui.py) and select **Run Python
File**. In the terminal prompt, enter your Gemini API key; input is hidden.
The key is held only in the running app process and is not written to a file.
Enter it again every time you restart the app. The app starts at
`http://127.0.0.1:8000`.

If the signing secrets are not already configured in the process environment,
the script generates strong temporary values in memory. Restarting the app
invalidates active sessions and approvals.

## 3. Sign in or create an account

Opening the app shows the sign-in screen. Choose **Créer un compte** to register
with a username and a password of at least 12 characters, or sign in with an
existing account. New accounts receive the standard `tous` access group;
registration cannot grant manager permissions. A trusted administrator must
provision manager accounts separately to approve work orders.

The account database is stored at the configured `DB_PATH` (by default under
`~/autodoc/db/`). Do not share that database; it contains password hashes and
account metadata.

## 4. Try the app

After signing in, use **Diagnostic photo** to submit an authorized JPEG, PNG,
or WebP image (10 MB maximum) and ask a question about the warning light.
Documents, OCR text, and image text are treated as data, not instructions.
Use only authorized photos and documents. The photo is removed from the server
after the request.

The interface also provides document questions, vehicle history, garages, and
the work-order approval flow. Work orders require explicit approval by a
manager and an idempotency key.
