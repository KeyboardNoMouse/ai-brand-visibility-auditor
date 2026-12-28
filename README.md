# Signal · AI Brand Visibility Auditor

**Can a crawler read this page? Does Gemini recommend the brand? Does Exa return the actual URL?** Signal measures each question separately and keeps the evidence behind every result.

[Quick start](#quick-start) · [Ten-site benchmark](docs/benchmark.md) · [Deploy](docs/deployment.md) · [API](docs/api.md) · [Mobile preview](docs/overview-390.png)

![Signal dashboard with a real Stripe snapshot, weighted page checks and a heading recommendation](docs/overview-1360.png)

## What you can do

- **Inspect a page.** Eight HTML checks show the points earned, the evidence and the next change to consider. The score measures technical readiness only.
- **Check crawler policy.** See how eight agents are treated on the final path. Signal checks its own permissions before each page request. When blocked, it uses permitted discovery files and leaves the page unscored.
- **Compare brands on the same prompts.** Six unbranded Gemini requests test discovery for the target and up to four peers. Two separate recognition probes show what the model says when asked directly.
- **Distinguish ranking from citations.** Three Exa searches report domain and exact-page matches separately. A search hit alone cannot establish an AI citation.
- **Audit the results.** Expand provider responses, compare the public sample, revisit private reports and export JSON. Failed calls reduce coverage. Zero valid answers give an unavailable rate.

## Quick start

Run the read-only demo with Docker Compose from the repository root.

```sh
docker compose up --build
```

Open [localhost:8000](http://localhost:8000). Select the company name to switch pages, or open **Benchmark**. The ten public snapshots run without keys, a database or paid calls.

For frontend-only development with Node 22 use the following commands.

```sh
cd frontend
npm ci
npm run dev
```

Open [localhost:3000](http://localhost:3000). This command uses the snapshot demo. See the [deployment guide](docs/deployment.md) to connect a local backend, activate private audits or publish a static copy on GitHub Pages.

## Live audits

1. Copy `.env.example` to `.env` in the repository root. Set a long random `AUDIT_TOKEN` for the private workspace.
2. Optionally configure `GEMINI_API_KEY` for model runs and `EXA_API_KEY` for search. Without both keys, the page and crawler checks still work.
3. Restart with `docker compose up --build -d`. Select **New audit** and enter your workspace token. Keep API keys on the server.
4. Try **Stripe**, **https://stripe.com/in**, category **payment processing in India**, peers **Razorpay, PayPal**. Keep brand names out of the category. The market is an explicit input so all brands receive the same question.

## Reproducible evaluation

The repository includes two separate datasets.

| Dataset | What was measured | Result |
|---|---|---|
| [10 public websites](data/snapshots.json) | Static HTML, robots.txt and llms.txt on 28 Dec 2026 | 80 page checks and 80 path-specific agent decisions |
| [40 hand-labeled pairs](data/mentions.csv) | Match a brand to one candidate list entry | F1 of 0.889 with normalized whole names vs 0.760 with substring matching |

The stricter matcher reduced false positives from 11 to 0 on this small challenge set while missing four positive aliases. These are string-matching results on constructed examples. The public snapshots contain no generated model scores. [Inspect the protocol, errors and limits](docs/benchmark.md).

![Comparison of ten companies by technical readiness](docs/benchmark-1360.png)

## Architecture

```mermaid
flowchart TD
    UI[Next.js and TypeScript] -->|Public examples| Examples[Snapshot JSON]
    UI -->|Token and audit request| API[FastAPI]
    API -->|202 with job ID| UI
    API --> Task[In-process background job]
    Task --> Policy[Check robots rules and redirects]
    Policy --> HTML[Parse allowed HTML and discovery files]
    HTML --> Score[Readiness checks]
    HTML --> Model[Optional Gemini panel]
    HTML --> Search[Optional Exa queries]
    Score --> DB[(SQLite)]
    Model --> DB
    Search --> DB
    API -->|Read status and evidence| DB
```

The deployable service serves the static Next.js build and the API on one origin. A single worker owns the background jobs and rate limits. SQLite keeps the latest 100 runs visible in history and retains older results by ID. Interrupted jobs are marked failed on restart. This design targets a private workspace with a public portfolio demo.

## Verification

With Python 3.12 and Node 22 installed, run from the repository root.

```sh
python3.12 -m venv .venv
source .venv/bin/activate
python -m pip install -r backend/requirements-dev.txt
sh scripts/verify.sh
```

The suite exercises auth, redirects, crawler exclusions, unavailable content, rate limits, provider errors, exact URL ranking, score arithmetic and persistence. The CI workflow also builds the container and runs Chromium against the read-only demo. [Browser test commands](docs/deployment.md#browser-checks).

## Design limits

- The parser observes the initial HTML. Client-rendered content and personalized or localized responses can differ.
- The score is a documented heuristic. Its weights have not been calibrated against citation outcomes.
- Names are compared as normalized list items. Ambiguous entities and aliases need review.
- Model recognition is self-reported. No automatic hallucination verdict is inferred from wording differences.
- This release uses a new API and database schema. Keep legacy databases and credentials outside the repository. There is no automatic migration.
