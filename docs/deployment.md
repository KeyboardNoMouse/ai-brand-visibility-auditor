# Run and deploy Signal

## Public portfolio demo

The public view uses checked-in public observations and needs no Gemini or Exa keys. GitHub Pages hosts that view only. The interactive benchmark, evidence, crawler table and JSON export work without a Python service.

**Preview locally** using Node 22 or a compatible newer version, from the project root.

```sh
cd frontend
npm ci
npm run demo
python3 -m http.server 3000 --bind 127.0.0.1 --directory out
```

Open [localhost:3000](http://localhost:3000). This build replaces `frontend/out`. Run `npm run build` before switching back to the full FastAPI service.

**Publish from GitHub** using the included manual workflow.

1. Push the source tree, including the hidden `.github` directory. If updating an existing repository, create a branch, keep its `.git` directory and compare the changes before merging. Remove outdated source files on the branch. Do not commit credentials or old audit databases.
2. In repository **Settings → Pages**, choose **GitHub Actions** as the publishing source.
3. Under **Actions → Publish read-only demo**, choose **Run workflow** on the branch you want to publish.
4. Open the URL listed by the deployment and add it to the repository's About section. The workflow uses the repository path from the Pages configuration. No API credentials are needed.

For a new empty remote only, initialize the extracted source folder and substitute your remote URL.

```sh
git init -b main
git add .
git diff --cached --stat
git commit -m "Build Signal brand visibility auditor and reproducible benchmark"
git remote add origin YOUR_EMPTY_REPOSITORY_URL
git push -u origin main
```

See [GitHub's custom Pages workflows](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).

## Private full stack

Use a single container or the local commands below. Set the workspace secret in the project root. On macOS or Linux, generate it using the following command.

```sh
cp -n .env.example .env
python3 -c "import secrets; print(secrets.token_urlsafe(32))"
```

Paste the generated value into the `AUDIT_TOKEN` entry in `.env` and keep it in a password manager. Supply this value when the dashboard requests a workspace token. The browser keeps it in memory until you lock the workspace or reload.

| Setting | Behavior |
|---|---|
| AUDIT_TOKEN | Empty disables live runs and private history. Otherwise supply at least 24 ASCII characters. |
| GEMINI_API_KEY | Optional, enables six discovery requests and two recognition requests before retries. |
| GEMINI_MODEL | Defaults to gemini-3.1-flash-lite. Set a model available to the account that supports generateContent with JSON output. |
| EXA_API_KEY | Optional, enables three top-ten searches before retries. |
| SIGNAL_DB | Path for a new SQLite database. Defaults to private/audits.db locally and /data/audits.db in Docker. |
| PORT | Docker defaults to 8000. The Compose file maps it to localhost:8000. |

**Docker Compose** from the repository root

```sh
docker compose up --build -d
docker compose ps
curl -fsS http://localhost:8000/api/health
```

The named volume persists across normal `docker compose down` cycles. Keep a backup before removing any volume.

**Without Docker** from the repository root

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
(cd frontend && npm ci && npm run build)
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000 --workers 1
```

Open [localhost:8000](http://localhost:8000). Rebuild after changing frontend code and restart the API after building. A fresh application starts with empty private history.

**Container hosts** should build the root Dockerfile with one replica and one worker. Use TLS, server-side secrets, a persistent writable mount at `/data` for UID 10001, a health probe at `/api/health` and an ingress body-size limit. Avoid services that terminate execution as soon as an HTTP response is sent. Live mode needs public IPv4 DNS and outbound HTTPS. Keep private networks blocked at the network boundary as well. The live HTTP client intentionally ignores proxy environment variables. Restrict ingress to trusted users for live mode. All token holders share one history and provider budget. Use the static demo for public traffic.

## Browser checks

Run these in a second terminal while the full service is running in read-only mode at port 8000.

```sh
source .venv/bin/activate
python -m pip install playwright
python -m playwright install chromium
python scripts/browser_check.py
```

Use `--screenshots` to regenerate the images in this directory. The smoke test expects the bundled panel. Update its Figma and Razorpay expectations after refreshing snapshots if public data changes.

## Operational boundaries

- Each server process limits live runs to two at once and 20 starts per rolling hour. Limits reset on restart. Set independent provider spending controls.
- The dashboard sends category text to configured providers, plus the brand name for the recognition probes. It never sends scraped HTML or the workspace token to model providers. Use public information only.
- SQLite stores the entered names and URLs, derived checks and provider evidence. It is not encrypted by the app. Keep the volume private and manage retention separately. Do not publish exported private reports without review.
- Only static HTTPS pages on port 443 without query strings, credentials or fragments are accepted. Pages are limited to 5 MB, discovery files to 512 KB. Some sites require a browser, a query string or a redirect outside the supported policy. Coverage will be incomplete.
- If migrating from an earlier version that exposed a provider key in error messages, rotate any affected key and keep old logs and databases private.
