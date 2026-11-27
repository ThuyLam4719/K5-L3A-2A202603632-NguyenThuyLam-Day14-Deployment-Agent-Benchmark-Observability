# Deployment Information

## Public URL

https://agent-production-c19b25b4.up.railway.app

## Platform

Railway — project `K5-Day14-Agent-CP6`, service `agent`, with a Railway Redis service. The service uses the Dockerfile in `06-lab-complete/` and the repository's `railway.toml`.

## Environment variables

Configured in Railway for the `agent` service: `AGENT_API_KEY`, `REDIS_URL` (Railway reference to `Redis.REDIS_URL`), `ENVIRONMENT=production`, `RATE_LIMIT_PER_MINUTE=10`, `DAILY_BUDGET_USD=1.0`, and `MONTHLY_BUDGET_USD=0`. Railway provides `PORT` at runtime. Secret values are not recorded here. The generated local API key is in the ignored file `06-lab-complete/.env`; do not commit or share it.

## Live checks

Checked on 2026-11-27 (Asia/Bangkok):

| Request | Result |
| --- | ---: |
| `GET /health` | 200 |
| `GET /ready` | 200 |
| `POST /ask` without `X-API-Key` | 401 |
| `POST /ask` with the configured key | 200 |

## Re-run the checks

From the repository root in Bash/WSL, load the local ignored key, then run the four commands. The commands print status codes only and do not expose the key:

```bash
set -a
source 06-lab-complete/.env
set +a
BASE='https://agent-production-c19b25b4.up.railway.app'
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/health"
curl -sS -o /dev/null -w '%{http_code}\n' "$BASE/ready"
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -d '{"question":"Hello"}'
curl -sS -o /dev/null -w '%{http_code}\n' -X POST "$BASE/ask" -H 'Content-Type: application/json' -H "X-API-Key: $AGENT_API_KEY" -d '{"question":"Hello"}'
```

## Screenshots

Required by the lab: `screenshots/dashboard.png`, `screenshots/running.png`, and `screenshots/test.png`. These still need to be captured from the Railway dashboard and browser after deployment. The computer-use runtime was unavailable in this session, so no screenshot evidence is claimed.
