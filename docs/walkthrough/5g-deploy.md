# Walkthrough: 5G deployment (Docker and demo protections)

Branch `ws/5g-deploy`. Two commits: demo protections in the app, then the container files.
The vocabulary (image, container, volume, health check, rate limit, ...) is defined in section 1
of `docs/DEPLOYMENT.md`; this file explains what changed and why, and how to see it yourself.

## 1. The problem in one paragraph

Until now Cited ran only on the laptop, from the venv, by hand. A deployment needs two things:
a package that runs the same way on any machine (Docker), and protection for when strangers use
it. The second matters more than it sounds: the answer model runs on Groq's free tier (about
200K tokens per day, about 2,600 tokens per answer measured, so about 75 answers per day). One
visitor with a loop could spend the whole day's quota in minutes. Also, most of the 44 papers
are not ours to redistribute, so a public demo must not serve their PDFs.

## 2. What changed

### Commit 1: demo protections (app code, all off by default)

| Change | File | Why |
|---|---|---|
| Rate limit per client per minute, and a daily cap for everyone | `app/core/rate_limit.py` | Protect the free LLM quota. Checked before retrieval, so a rejected request costs nothing. Returns HTTP 429 with `Retry-After`. |
| `SERVE_PDFS=false` turns off `/papers/{doc_id}` and the page highlight endpoint (404) | `app/api/routes.py` | Do not host papers we may not redistribute. |
| Citations carry a `source_url` (the arXiv page) when the paper has one | `app/core/paper_links.py`, `paper_links.json` | Readers can still check the source. 25 of 44 papers have an arXiv link; the other 19 show name and page only. |
| CORS: no other website may call the API from a browser (`CORS_ORIGINS` empty) | `app/main.py` | The UI calls the API from its own server, so it is unaffected. |
| The UI shows arXiv links when PDFs are off, and a clear message on 429 | `frontend/streamlit_app.py` | A visitor should see "limit reached", not a stack trace. |

Every switch is an environment variable that is unset by default. Local runs, the tests and the
evaluation scripts behave exactly as before. Tests: `tests/test_demo_protection.py`.

### Commit 2: container files

- `Dockerfile`, two stages. Stage 1 installs the locked requirements (CPU-only PyTorch) and
  downloads the two models (bge-small, MiniLM cross-encoder) into the image. Stage 2 copies only
  the results, creates a non-root user `cited`, sets a health check on `/health`, and starts
  one uvicorn worker. The models are baked in, so start-up needs no internet and no download.
- `docker-compose.yml` (local mode): API on host port 8765, UI on 8501, PDFs served, no limits.
  The index in `./data` is mounted, not baked in (built from papers, and it changes on rebuild).
- `docker-compose.demo.yml` (demo mode, layered on top): the API gets no public port, PDFs off,
  2 answers per minute (was 6; see section 8), 60 per day, only `chroma_db` and `bm25_index` mounted.
- `.dockerignore`: keeps `data/`, `venv/`, `.env`, results and git history out of the build.
- `docs/DEPLOYMENT.md`: glossary, local run, AWS free-plan facts with sources and dates,
  instance choice, the owner's step-by-step list, rollback and key rotation.

## 3. Decisions and their evidence

| Decision | Alternatives | Why this one |
|---|---|---|
| Daily cap 60 | 75 (the arithmetic maximum); no cap | 200K / 2,600 is about 75; 60 leaves room for repair calls and retries. Without a cap the quota is unprotected. |
| Limiter in process memory | Redis; a reverse-proxy limit | One worker, one container: memory is correct and needs no extra service. It breaks with several workers or instances (each counts on its own); that is written in the module docstring. |
| API not published in demo mode | Publish it with the same limits | If the API had a public port, anyone could call it directly. Only the UI is exposed. |
| Index mounted, not baked | Bake `data/` into the image | The image would then contain text from papers we may not redistribute, and every index rebuild would need a new image. |
| Models baked into the image | Download at start | No network at start, faster and repeatable start-up; the cost is image size (below). |
| One uvicorn worker | Several workers | The models take about 1.4 GiB per process; the free instance has 4 GiB. One worker also keeps the in-memory limiter correct. |
| c7i-flex.large on AWS | t8i.small or t9g.small (2 GiB) | Measured: the API container uses 1.37 GiB after one answer. 2 GiB leaves too little for the OS, Docker and the UI. |

## 4. Measured (2026-12-15, owner's laptop, demo mode, `docker stats`)

- Image 4.06 GB. Most of it is CPU PyTorch plus the evaluation libraries (Ragas and its
  dependencies) that share the one lock file. Not reduced: a separate serving lock would cut it,
  logged as gap S35.
- API container 1.37 GiB after start and one answer; UI 66 MiB.
- One answer end to end in the container: 3.5 s (rerank 1.7 s, generate 1.4 s).
- Checked by hand: both containers healthy; `whoami` prints `cited`; the 7th request in a
  minute gets 429; `/papers/...` returns 404.

Not verified: local mode (`docker-compose.yml` alone) was not run as a container test, only
demo mode. Anything on AWS: nothing is deployed.

## 5. Known limits (honest list)

- The per-minute limit is effectively global: all visitors reach the API through the UI server,
  so they share one IP. The daily cap is the real guard. Per-visitor limits would need the UI to
  forward the visitor's address. Gap S34.
- 19 of 44 papers have no public link in the demo (name and page only). Gap S34.
- `/health` is liveness only: it stays green when Groq is down (gap S24, by design).
- No HTTPS until the owner decides on a domain (Caddy would then issue the certificate).
- The AWS free plan lasts at most 6 months; the local Docker run is the reproducible path.

## 6. See it yourself

Start Docker Desktop first. Then:

```powershell
python -m pytest -q tests/test_demo_protection.py
```

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml up --build
```

In a second terminal:

```powershell
docker compose ps
```

```powershell
docker compose exec api whoami
```

Ask seven questions in the UI within a minute (http://localhost:8501): the seventh shows the
limit message. Stop everything with:

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml down
```

## 7. Interview line

"I packaged it as one image with the models baked in and the index mounted, and ran it in two
modes from the same image, configured only by environment variables. The public mode protects
the scarcest resource, the free LLM quota, with a rate limit and a daily cap that are checked
before any work is done, hides the API behind the UI, and serves no copyrighted PDFs. I sized the
instance from measured memory, 1.4 GB for the API, not from a guess."

## 8. Update 2026-12-17: preparing for AWS (t3.small)

Three things were settled before the first deploy, each with a measurement.

**Build off the server.** Installing PyTorch is the most memory-hungry step, and t3.small has
2 GiB. So the image is built on the laptop, saved to a file (`docker save | gzip`, 986 MiB for
`cited:0b5b99d`), copied with `scp`, and loaded on the server (`docker load`). The server only
runs it (`up -d --no-build`). This also means the server runs the exact image that was measured.

**Peak memory under real questions.** `docker stats` shows memory now; the kernel's cgroup file
`memory.peak` shows the highest it has ever been. With both containers pinned to 2 CPUs
(`docker-compose.measure.yml`) and 5 real golden questions (`scripts/measure_deploy.py`): API
peak 1,095 MiB, UI 73 MiB, answers 3.0-4.3 s. With Ubuntu and Docker that is about 1.5-1.6 GiB of
2 GiB, so the server also gets 2 GB of swap. If it does not fit, the fallback is unchanged: switch
the instance type to c7i-flex.large (4 GiB), no rebuild.

**Reranker decided first: kept** (ADR 005, addendum 2026-12-17). On 2 CPUs it costs 1.6-2.0 s per
answer and uses a fraction of the 1.1 GiB; it gains 4 page hits net on v2; t3.small earns more CPU
credits than the demo can spend; and every reported number was measured with it.

**A bug found by measuring:** at 6 answers per minute, 2 of 5 quick real questions failed with
the provider's rate-limit error. Groq's free tier allows 8K tokens per minute and each answer uses
about 3K, so only about 2 answers fit in a minute. The demo limit is now 2 per minute; a third
request gets our own 429 (checked: third non-question in a minute returned 429, Retry-After 59,
no tokens spent). Gap S36.

See it yourself (Docker Desktop running):

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml -f docker-compose.measure.yml up -d --no-build
```

```powershell
Get-Content scripts/measure_deploy.py -Raw | docker compose -f docker-compose.yml -f docker-compose.demo.yml exec -T api python -
```

Interview line: "I sized the server from peak memory under real queries, not from a guess, pinned
to the same CPU count as the target. Measuring also exposed a mismatch between my rate limit and
the provider's tokens-per-minute limit, which I fixed so users get a clear 'wait a minute' instead
of an error."
