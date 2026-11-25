# Crumb

Crumb is a small ordering service for a bakery. `api/` is a Flask service (Python 3.10) that charges orders through Stripe, renders HTML receipts, drafts product descriptions with the OpenAI API and reads ingredient prices from a supplier; it reads `STRIPE_SECRET_KEY`, `OPENAI_API_KEY` and `SUPPLIER_API_URL` from the environment (see `.env.example`). `web/` is a Node 16 server that prints counter receipts and lists supplier prices from the API (`API_URL`, default `http://localhost:8080`). `worker/` is a Go 1.19 service that serves the daily bake sheet from `worker.yaml` to callers with a signed JWT.

To run the tests: in `api/`, `pip install -r requirements-dev.txt` and then `pytest`; in `web/`, `npm ci --ignore-scripts` and then `npm test`; in `worker/`, `go test ./...`. The CI workflow in `.github/workflows/ci.yml` runs the same commands on pull requests.

Do not deploy this code: several dependencies are pinned to versions with published security advisories.
