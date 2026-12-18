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
  page (25 of 44 papers have one; the rest show name and page). Limits: 2 answers per minute, 60
  per day. Only `chroma_db` and `bm25_index` are copied to the server: no PDFs, no crops.

Why these limits: Groq's free gpt-oss-20b limits are 8K tokens per minute and 200K per day
(`docs/research/llm-providers.md`). Five real answers in the container on 2026-12-17 used
2,806-3,268 tokens each, so the provider allows about 2 answers per minute and about 65 per day.
At the earlier setting of 6 per minute, 2 of 5 quick queries failed with the provider's rate-limit
error (HTTP 503, `provider_rate_limit` in the request log). At 2 per minute the third request in a
minute gets our own 429 with `Retry-After`, which the UI explains. 60 per day leaves room for repair
calls.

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

t3.small is 2 vCPU, 2 GiB and c7i-flex.large 2 vCPU, 4 GiB (AWS price data, read 2026-12-17,
next section). Not confirmed: whether AWS Budgets is free.

**What this means for Cited:** the free-plan demo is temporary by design. It runs at most 6
months, and stops earlier if the credits are spent. The README must say so, and the project must
not depend on the demo being up (the local Docker run is the reproducible path).

### Measured before deploying (owner's laptop, demo mode)

2026-12-15, all CPUs, `docker stats`: image 4.06 GB; API 1.37 GiB after one answer (current
usage); UI 66 MiB; one answer 3.5 s; healthy, non-root, 429 over the limit, 404 on `/papers`.

2026-12-17, **both containers pinned to 2 logical CPUs** (`docker-compose.measure.yml`, like the
2 vCPUs of t3.small and c7i-flex.large), image `cited:0b5b99d`, 5 real golden questions
(G09, G14, G42, G57, G108) through `/answer` with `scripts/measure_deploy.py`:

| | value |
|---|---|
| PyTorch threads / visible CPUs | 2 / 2 |
| API memory after start, before any query | 723 MiB |
| **API peak memory over the 5 queries** (cgroup `memory.peak`) | **1,095 MiB** |
| API memory after the queries | 915 MiB |
| UI peak memory (no UI traffic) | 73 MiB |
| Rerank per request | 1.6-2.0 s |
| Generate per request | 1.0-1.5 s |
| End to end per answer | 3.0-4.3 s |
| Tokens per answer | 2,806-3,268 |
| Answers refused | 0 of 5 |

Caveat: 2 laptop CPUs are not identical to 2 AWS vCPUs (a vCPU is one hyperthread); re-measure
on the instance with the same script after deploying.

### Measured on the instance (t3.small, Mumbai, 2026-12-17)

Same image (`cited:0b5b99d`, image ID `5cbb278e4567`, identical to the laptop's), same index,
same script and questions, run by the owner on the server right after `up -d --no-build`; then
`free -h` and `docker stats --no-stream`:

| | laptop, 2 CPUs | t3.small |
|---|---|---|
| PyTorch threads / visible CPUs | 2 / 2 | **1 / 2** |
| API cgroup memory before queries (`memory.current`) | 723 MiB | 1,018 MiB |
| **API cgroup peak** (`memory.peak`) | 1,095 MiB | **1,206 MiB** |
| API after the queries (`docker stats`, excludes reclaimable file cache) | - | 540 MiB |
| UI (`docker stats`) | 73 MiB | 56 MiB |
| Rerank per request | 1.6-2.0 s | 3.0-4.4 s |
| Generate per request | 1.0-1.5 s | 0.9-4.1 s |
| End to end per answer | 3.0-4.3 s | 4.3-9.1 s (9.1 s was the first query) |
| Tokens per answer | 2,806-3,268 | 2,698-3,320 |
| Answers refused | 0 of 5 | 1 of 5 (G42) |
| Host after the run (`free -h`) | - | used 1.0 GiB, available 901 MiB, swap used 252 MiB of 2 GiB |

Ubuntu plus Docker before the app started: 437 MiB used (`free -h`), close to the 300-400 MiB
estimate.

Reading it:
- **Memory fits.** No container was killed, 901 MiB stayed available and swap use was 252 MiB.
  The cgroup numbers count file cache the kernel can drop (the model files read from disk),
  which is why `memory.current` (about 1 GiB) is higher than what `docker stats` shows (540 MiB).
- **Reranking is about 2 times slower** because PyTorch used 1 thread, not 2. PyTorch defaults
  to the number of physical cores, and the 2 vCPUs of a t3.small are two hyperthreads of one
  core (to confirm: `lscpu` on the server should show `Core(s) per socket: 1`). Answers still
  take under 10 s, far below the 20 s fallback trigger.
- **G42 was refused on the server but answered on the laptop.** Same image and index; the
  generator (Groq) is not deterministic even at temperature 0, and G42 is one of the borderline
  items the reranker only just gained (ADR 005). One item in five is not a rate; the measured
  refusal numbers remain those in `eval/results/FINAL_2026-12-16.md`.

**Decision: t3.small confirmed. None of the fallback triggers fired**, so c7i-flex.large is not
needed.

### Instance choice: t3.small, with c7i-flex.large as the fallback

Memory budget on t3.small (2 GiB): API peak 1,095 MiB + UI about 75 MiB + Ubuntu and Docker
(estimate, not measured: 300-400 MiB) is about 1.5-1.6 GiB. It fits with little margin, so the
server also gets 2 GB of swap as a safety net. The build, which needs the most memory (installing
PyTorch), does not run on the server: the image is built on the laptop and shipped as a file.

CPU: t3 instances are burstable. A t3.small earns 24 CPU credits per hour (one credit is one
vCPU at 100% for one minute; baseline 20% per vCPU; at most 576 credits banked;
https://docs.aws.amazon.com/AWSEC2/latest/UserGuide/burstable-credits-baseline-concepts.html,
read 2026-12-17). One answer uses about 2 s on 2 vCPUs, about 0.07 credits. At the demo's maximum
of 2 answers per minute that is about 8 credits per hour, below the 24 earned, so the reranker
always runs at full speed. Choose credit specification "Standard" so a surge is throttled instead
of billed.

**Fallback, unchanged:** if the API is killed for lack of memory, swap use stays high, or answers
take more than about 20 s, stop the instance, change its type to **c7i-flex.large** (2 vCPU,
4 GiB), and start it. Same disk, same image, no rebuild. It draws credits about 4 times faster.

### What it costs in credits (AWS public price list, read 2026-12-17)

The free plan does not make eligible instances free: they draw down the credits. On-demand Linux
prices from AWS's price data (`b0.p.awsstatic.com/pricing/2.0/meteredUnitMaps/ec2/...`, the data
behind https://aws.amazon.com/ec2/pricing/on-demand/), same in us-east-1 and ap-south-1 (Mumbai)
for c7i-flex.large:

| Type | vCPU / memory | $/hour | 24/7 for 30 days |
|---|---|---|---|
| c7i-flex.large | 2 / 4 GiB | 0.0848 | about $61 |
| t3.small | 2 / 2 GiB | 0.0208 (us-east-1), 0.0224 (Mumbai) | about $15-16 |

Add the disk (20 GiB gp3) and the public IPv4 address; check both in the console's cost estimate.
With $100 of credits, c7i-flex.large running all day lasts roughly 6 weeks; t3.small lasts the
whole 6-month plan. When the credits run out the free plan suspends the account; it does not
start charging the card (FAQ, Free Plan Q3 and Q5).

### Steps (the owner does these; each needs her account)

1. **Account:** free plan, MFA on for the root user. Check credits (Billing, Credits) and the
   Explore AWS widget on Console Home, filter "Earn AWS credits".
2. **Spending guard, before anything else:** Billing, Budgets, monthly cost budget with an email
   alert. Rule 11: no instance is launched before this exists.
3. **Launch the instance** (region ap-south-1, Mumbai): Ubuntu Server 24.04 LTS, 64-bit (x86),
   type **t3.small**, a new key pair (`.pem` stays in `~/.ssh` on the laptop, never in the repo),
   20 GiB gp3, credit specification Standard.
4. **Firewall (security group):** SSH (22) from "My IP" only; HTTP (80) from anywhere. Nothing
   else. The API port is never opened. If SSH or scp later times out on port 22 while the
   website still loads, the laptop's public IP has changed (seen 2026-12-18): Security tab ->
   security group -> Edit inbound rules -> SSH source "My IP" -> Save. Check with
   `Test-NetConnection <ip> -Port 22`. A stop/start also changes the instance's public IP.
5. **Server preparation:** 2 GB swap file; Docker from Docker's install script
   (https://docs.docker.com/engine/install/ubuntu/); add the `ubuntu` user to the `docker` group;
   `git clone https://github.com/Tanya206/Cited.git` (for the compose files and code paths).
6. **Ship the image** (no build on the server). On the laptop, from Git Bash:
   `docker save cited:<tag> cited:latest | gzip -1 > ~/cited-image/cited-<tag>.tar.gz`
   (2026-12-17: `cited:0b5b99d`, 986 MiB, 43 s), then `scp` it to the server, and on the server
   `gunzip -c cited-<tag>.tar.gz | docker load`, then delete the file. Check with `sha256sum` on both
   sides that the file arrived intact. The image is linux/amd64, which matches t3 and c7i
   (Intel); it would not run on the Graviton types (t4g, t9g).
7. **Index only:** `scp -r data/chroma_db data/bm25_index` to `~/Cited/data/` (about 63 MB), then
   `sudo chown -R 10001:10001 ~/Cited/data` so the container user `cited` (uid 10001) owns it.
8. **Secrets:** `cp .env.example .env`, put the Groq key in it with `nano`, add `DEMO_PORT=80`.
   It never leaves the instance and is never committed.
9. **Start:** `docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --no-build`.
10. **Check:** `docker compose ... ps` shows both healthy; open `http://<public-ip>/`; run
    `scripts/measure_deploy.py` as in the measurement above, plus `free -h`, and record the numbers.

HTTPS needs a domain name and a reverse proxy (Caddy obtains the certificate automatically).
Not set up yet: TODO(owner) decide whether the demo needs a domain.

## 5. Rollback and key rotation

**Version every deploy.** The image is tagged with the commit it was built from
(`cited:<short-sha>`), and each shipped file keeps that tag in its name. Keep the previous file
on the laptop.

**Deploy a new version:** build on the laptop (`docker build -t cited:<new> -t cited:latest .`),
ship it as in step 6, then on the server `git pull` and
`docker compose -f docker-compose.yml -f docker-compose.demo.yml up -d --no-build`.

**Rollback:** load the previous image file (or, if it is still on the server,
`docker tag cited:<last-good> cited:latest`), `git checkout <last-good>` for the matching compose
files, and run the same `up -d --no-build`. The index is mounted, so it is not affected.

**Rotate the provider key** (after a leak, or routinely): create a new key in the provider
console, put it in `.env` on the instance, `docker compose ... up -d --no-build` (containers restart with the
new value), then revoke the old key in the console. No code change, no rebuild, nothing in Git.

**Shut it down** (to stop using credits): `docker compose ... down`, then stop or terminate the
instance in the EC2 console. Terminating also deletes its disk.
