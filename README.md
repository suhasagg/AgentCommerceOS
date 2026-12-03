# AgentCommerceOS
**Autonomous agent commerce, relationship-aware discovery and policy-controlled settlement.**

![System architecture](docs/graphics/architecture.svg)

An independent, production-oriented reference implementation for agent-to-agent procurement. Designed around the emerging agent commerce ecosystem; not affiliated with Coinbase, Circle, Virtuals or Chainlink.

## What runs today
Native LangGraph workflow, capability and wallet graph retrieval, deterministic offer ranking, fail-closed spending policy, digest-bound approval, durable SQLite orders and simulated USDC ledger, idempotency, audit history, FastAPI, browser console, Docker and automated test suite.

**Simulation only:** no real payments, wallet keys, live x402, ERC-8004, MCP, A2A or LLM synthesis. The external integrations and full GraphRAG design are documented as a roadmap, not implemented features.

## Commerce lifecycle
![Commerce workflow](docs/graphics/workflow.svg)

## Relationship-aware agent discovery
![Trust graph](docs/graphics/trust-graph.svg)

The sample graph excludes agents sharing a blocked wallet, retrieves provenance paths and ranks remaining providers by reputation and price.

## Settlement and security
![Settlement](docs/graphics/settlement.svg)

Amounts use integer USDC micro-units. Above 0.1 USDC the example policy requires separate approval; maximum single order 0.5 USDC, daily simulated spend 2 USDC. The demo ledger never broadcasts transactions.

## Web3 adaptation roadmap
![Integrations](docs/graphics/integrations.svg)

See [protocol integration design](docs/integration-roadmap.md) and [architecture and security invariants](docs/architecture.md).

## Run locally
Requires Python 3.11+.
```bash
python -m venv .venv
source .venv/bin/activate
pip install -e '.[dev]'
export COMMERCE_API_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
export COMMERCE_APPROVAL_KEY="$(python -c 'import secrets; print(secrets.token_hex(32))')"
uvicorn commerce.api:create_app --factory --host 127.0.0.1 --port 8000
```
Open http://127.0.0.1:8000 for the commerce console or /docs for OpenAPI. Use the generated keys in the appropriate fields. Do not publish them. Docker: export the same keys and run `docker compose up --build`.

Example:
```bash
curl -X POST http://127.0.0.1:8000/v1/orders \
  -H "Authorization: Bearer $COMMERCE_API_KEY" \
  -H 'Idempotency-Key: sample-order-001' -H 'Content-Type: application/json' \
  -d '{"capability":"research","goal":"Compare providers","budget":250000}'
```
Copy the returned order ID and digest into the approval endpoint or UI. Then POST /v1/orders/{id}/settle. Replaying settlement returns the same simulated receipt.

## Tests
```bash
pytest -q
```
Tests cover graph filtering, budget enforcement, authentication, separate approval, digest mismatch, idempotency and daily caps. CI configuration is included; the commit itself does not establish test success.

## Repository map
| Path | Responsibility |
|---|---|
| commerce/workflow.py | LangGraph orchestration |
| commerce/graph.py | Fixture relationship retrieval |
| commerce/policy.py | Deterministic spending checks |
| commerce/store.py | Transactions and simulated settlement |
| commerce/api.py | Authenticated REST API |
| commerce/static/ | Browser console |
| tests/ | Behavioral regression tests |
| docs/ | Architecture and adaptation roadmap |

Before production use: integrate audited payment infrastructure, deploy tenant-scoped authentication, test live protocols on testnets and complete the security and operational checklist.
