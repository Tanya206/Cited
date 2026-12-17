# Deployment

How Cited is packaged and run, locally and as a public demo. Workstream 5G.

## 1. Words used in this document

| Term | Meaning here |
|---|---|
| **Image** | A frozen, read-only package of everything the app needs to run: Python, the locked libraries, the two models and our code. Built once from the `Dockerfile`. Like a program installer that already contains its own operating system files. |
| **Container** | A running copy of an image, isolated from the rest of the machine. Many containers can run from one image (we run two: `api` and `ui`). |
| **Dockerfile** | The recipe for the image: start from `python:3.14-slim`, install `requirements.txt`, download the models, copy the code, set the start command. |
| **Multi-stage build** | The Dockerfile has two stages. The first installs and downloads; the second copies only the results. Build tools and caches stay behind, so the final image is smaller and has less to attack. |
| **Layer / build cache** | Each Dockerfile step is saved as a layer. If `requirements.txt` did not change, Docker reuses the slow install layer and only re-copies the code. That is why dependencies are installed before the code is copied. |
| **Docker Compose** | A file (`docker-compose.yml`) that describes several containers, their settings and how they connect, started with one command. |
| **Volume / bind mount** | A folder from outside the container made visible inside it. We mount `./data` (the index) instead of baking it into the image, because the index is built from papers we may not redistribute, and it changes on every rebuild. |
| **Port mapping** | `"8765:8000"` means: traffic to port 8765 on the host goes to port 8000 inside the container. |
| **Environment variables** | Settings passed to a container at start (`SERVE_PDFS`, `DAILY_ANSWER_CAP`, the API key). The same image runs locally and in the demo; only the variables differ. Secrets are never written into the image. |
| **Health check** | A command Docker runs every 30 s (`GET /health`). If it fails 3 times the container is marked unhealthy. The UI waits for the API to be healthy before starting. |
| **Liveness vs readiness** | Liveness: "is the process alive?" Readiness: "can it serve real requests?" Our `/health` is liveness only; it stays green while the LLM provider is down, by design (gap S24), so a provider outage does not restart a healthy server. |
| **Non-root user** | The app runs as user `cited`, not as the administrator (`root`). If someone found a bug that let them run code, they would not own the container. |
| **Rate limit** | At most N answers per client per minute (`RATE_LIMIT_PER_MINUTE`). Extra requests get HTTP **429 Too Many Requests** with `Retry-After`. |
| **Request cap (daily cap)** | At most N answers per UTC day for everyone together (`DAILY_ANSWER_CAP`). Protects the free LLM quota, which is the scarcest resource. |
| **CORS** | A browser rule: JavaScript on website A may call an API on site B only if B allows A. Our API allows no other site (`CORS_ORIGINS` empty). The UI calls the API from its own server, so it is not affected. |
| **Reverse proxy / TLS (HTTPS)** | A front server (for example Caddy or nginx) that receives internet traffic on port 443, handles the HTTPS certificate and forwards requests to the app. Needed for a public URL with a padlock. |
| **Instance (EC2)** | A rented virtual machine on AWS. "Instance type" is its size (CPUs, memory). |
| **Security group** | AWS's firewall for an instance: which ports are open to whom. |
| **Billing alarm / budget** | AWS alerts that email you when spending passes a set amount. Set before anything is deployed (rule 11). |
| **Rollback** | Going back to the previous working version: start the previous image tag. |
| **Secret rotation** | Replacing an API key with a new one (for example after a leak) without changing code: new key in `.env`, restart the container, revoke the old key at the provider. |

## 2. What runs where

```
visitor's browser ──> ui container (Streamlit, :8501) ──> api container (FastAPI, :8000) ──> Groq (LLM)
                                                              │
                                                    mounted ./data: Chroma + BM25 index
```

- **Local mode** (`docker-compose.yml`): both ports published (UI 8501, API 8765), PDFs and
  highlighted pages served, no limits.
- **Demo mode** (adds `docker-compose.demo.yml`): only the UI is published; the API has no public
  port, so the limits cannot be bypassed. `SERVE_PDFS=false`: citations link to the paper's arXiv
  page (25 of 44 papers have one; the rest show name and page). Limits: 6 answers per minute, 60
  per day. Only `chroma_db` and `bm25_index` are copied to the server: no PDFs, no crops.

Why 60 per day: Groq's free gpt-oss-20b limit is 200K tokens per day (`docs/research/llm-providers.md`);
answers measured at about 2,600 tokens each (`eval/answer_runs_v2.jsonl`, mean of 90), so about 75
answers fit. 60 leaves room for repair calls and retries.

Known limit of the per-minute rule: the UI calls the API from its own server, so all visitors
share one address and the per-minute limit works as a global throttle (`app/core/rate_limit.py`).

## 3. Run it locally

Prerequisites: Docker Desktop running; a built index in `data/` (see README); `.env` made from
`.env.example` with your provider key.

```powershell
docker compose up --build
```

Then open http://localhost:8501 (UI) and http://localhost:8765/docs (API). Stop with `Ctrl+C`,
or `docker compose down`.

Demo mode on your own machine (to rehearse what the public sees):

```powershell
docker compose -f docker-compose.yml -f docker-compose.demo.yml up --build
```

Useful checks:

```powershell
docker compose ps                      # both services "healthy"?
docker compose logs api --tail 50      # start-up and request lines
docker compose exec api whoami         # prints "cited", not "root"
```

## 4. Deploy to AWS (owner's hands: gate G5)

### What the AWS free plan gives (read 2026-12-15 from AWS's own pages)

| Fact | Source |
|---|---|
| New accounts get $100 in credits at sign-up and can earn up to $100 more ("up to $200 over 6 months") | https://aws.amazon.com/free/ |
| A payment method "isn't required to sign up for most new customers"; AWS may ask for one to verify identity | https://aws.amazon.com/free/free-tier-faqs/ (Q4) |
| The free plan ends after 6 months or when the credits run out, whichever comes first. "No charges incurred unless you upgrade to a Paid plan" | /free/ and FAQ (Free Plan Q3) |
| When it ends, AWS **suspends** the account; data is kept 90 days, then the account is erased unless upgraded | FAQ (Free Plan Q5) |
| Free-tier eligible EC2 types: t3.micro, t3.small, t4g.micro, t4g.small, t8i.micro, t8i.small, t9g.micro, t9g.small, c7i-flex.large, m7i-flex.large | https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/ec2-free-tier-usage.html |
| c7i-flex.large: 2 vCPU, 4 GiB memory | https://aws.amazon.com/ec2/instance-types/compute-optimized/ |
| t8i.small / t9g.small: 2 vCPU, 2 GiB | https://aws.amazon.com/ec2/instance-types/general-purpose/ |

Not confirmed from AWS pages: memory of t3.small, t4g.small and m7i-flex.large (the page was
cut off when read), the hourly cost each type draws from the credits, and whether AWS Budgets
is free. Check these in the AWS console before choosing.

**What this means for Cited:** the free-plan demo is temporary by design. It runs at most 6
months, and stops earlier if the credits are spent. The README must say so, and the project must
not depend on the demo being up (the local Docker run is the reproducible path).

### Measured on the owner's laptop (2026-12-15, demo mode, `docker stats`)

| | value |
|---|---|
| Image size | 4.06 GB (CPU PyTorch plus the evaluation libraries in the shared lock file) |
| API container memory after start and one answer | 1.37 GiB |
| UI container memory | 66 MiB |
| One answer, end to end inside the container | 3.5 s (rerank 1.7 s, generate 1.4 s) |
| Health, non-root user, 429 on the 7th request in a minute, 404 on `/papers` | all checked |

**Instance choice: c7i-flex.large** (free-tier eligible; 2 vCPU, 4 GiB). The API alone needs
about 1.4 GiB, so the 2 GiB types (t8i.small, t9g.small) leave too little for the OS, Docker and
the UI. Rerank on 2 vCPUs will be slower than on the laptop (16 logical CPUs); measure it after
deploying with `python -m eval.request_report`. Check the hourly credit cost in the console first.

### What it costs in credits (AWS public price list, read 2026-12-17)

The free plan does not make eligible instances free: they draw down the credits. On-demand Linux
prices from AWS's price data (`b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/...`, the data
behind https://aws.amazon.com/ec2/pricing/on-demand/), same in us-east-1 and ap-south-1 (Mumbai)
for c7i-flex.large:

| Type | vCPU / memory | $/hour | 24/7 for 30 days |
|---|---|---|---|
| c7i-flex.large | 2 / 4 GiB | 0.0848 | about $61 |
| t3.small | 2 / 2 GiB | 0.0208 (us-east-1), 0.0224 (Mumbai) | about $15-16 |

Add the disk (30 GB gp3) and the public IPv4 address; check both in the console's cost estimate.
With $100 of credits, c7i-flex.large running all day lasts roughly 6 weeks; t3.small lasts the
whole 6-month plan. When the credits run out the free plan suspends the account; it does not
start charging the card (FAQ, Free Plan Q3 and Q5).

### Steps (the owner does these; each needs her account)

1. **Account:** create the AWS account on the free plan. Turn on MFA for the root user.
2. **Spending guard, before anything else:** in Billing, create a budget with an email alert
   (for example at $1 actual and $5 forecast). Rule 11: no instance is launched before this exists.
3. **Launch the instance:** EC2, Ubuntu Server LTS, type c7i-flex.large, a new key pair (the
   `.pem` file stays on your laptop, never in the repo), storage about 30 GB (check what the free
   plan includes).
4. **Firewall (security group):** SSH (22) from "My IP" only; HTTP (80) from anywhere. Nothing
   else. The API port is never opened.
5. **Install Docker** on the instance, following Docker's own instructions for Ubuntu
   (https://docs.docker.com/engine/install/ubuntu/).
6. **Code:** `git clone https://github.com/Tanya206/Cited.git` on the instance.
7. **Index only:** copy `data/chroma_db` and `data/bm25_index` from the laptop with `scp`
   (about 64 MB). No PDFs, no crops.
8. **Secrets:** create `.env` on the instance by hand (`nano .env`) from `.env.example`. It never
   leaves the instance and is never committed.
9. **Start:** add `DEMO_PORT=80` to `.env` (the UI is then served on the normal web port), then
   `docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build`.
10. **Check:** `docker compose ps` shows both healthy; open `http://<public-ip>/`.

HTTPS needs a domain name and a reverse proxy (Caddy obtains the certificate automatically).
Not set up yet: TODO(owner) decide whether the demo needs a domain.

## 5. Rollback and key rotation

**Version every deploy.** Build with the commit as the tag, so each version can be restarted:

```bash
git pull && docker build -t cited:$(git rev-parse --short HEAD) -t cited:latest .
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d
```

**Rollback:** check out the last good commit and start it again (the index is mounted, so it is
not affected):

```bash
git checkout <last-good-commit>
docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --build
```

**Rotate the provider key** (after a leak, or routinely): create a new key in the provider
console, put it in `.env` on the instance, `docker compose ... up -d` (containers restart with the
new value), then revoke the old key in the console. No code change, no rebuild, nothing in Git.

**Shut it down** (to stop using credits): `docker compose ... down`, then stop or terminate the
instance in the EC2 console. Terminating also deletes its disk.
