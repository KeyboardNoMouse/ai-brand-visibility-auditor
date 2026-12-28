# API contract

The FastAPI application and the exported UI share one origin. These examples assume a running private server and a shell variable named `AUDIT_TOKEN` containing the workspace secret.

| Method | URL | Authorization | Returns |
|---|---|---|---|
| GET | /api/health | Public | Service and configuration flags |
| GET | /api/examples | Public | Static public reports |
| POST | /api/audits | Bearer token | HTTP 202 with id and queued status |
| GET | /api/audits | Bearer token | Latest 100 jobs |
| GET | /api/audits/{id} | Bearer token | Status and report or error |

```sh
curl -fsS http://localhost:8000/api/audits \
  -H "Authorization: Bearer $AUDIT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"name":"Stripe","url":"https://stripe.com/in","category":"payment processing in India","peers":["Razorpay","PayPal"]}'

curl -fsS "http://localhost:8000/api/audits/JOB_ID" \
  -H "Authorization: Bearer $AUDIT_TOKEN"
```

Poll the returned ID every 1.5–2 seconds. A job progresses through queued, reading and evaluating before done or failed. A done job can contain missing measurements. The server deadline is 120 seconds and provider panels have a 65-second timeout.

- `result.score` is a 0–100 HTML readiness heuristic. A null score with a reason means the HTML was unavailable.
- `result.bots` evaluates the audited path for the tracked agents. Access permission does not prove a visit.
- `result.ai` and `result.retrieval` are null when disabled. Otherwise inspect error, valid request counts and individual run evidence. Only valid brand lists contribute to rates. A null share means no tracked brand was mentioned.
- A 401 indicates disabled access or an invalid token, a 404 an unknown job ID, a 422 invalid inputs and a 429 a workspace limit.
- The provider integrations use [Gemini](https://ai.google.dev/gemini-api/docs/structured-output) and [Exa](https://docs.exa.ai/reference/search). Credentials belong in the backend environment.
